"""Compile a generated scenario for ScenarioRunner 0.9.16 and capture its RGB camera."""

import io
import json
import logging
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from . import CARLA_UNSUPPORTED_TYPES

FPS = 25
WIDTH, HEIGHT = 960, 540
CAMERA_VIEWS = ("chase", "driver", "top")
CAMERA_FILES = {"chase": "video.mp4", "driver": "video_driver.mp4", "top": "video_top.mp4"}
MAX_CAPTURE_SECONDS = 36
TOWN = "Town05_Opt"
TOWN_ROAD = 34
TOWN_START = 123.278
# R40: every car gets this controller (NpcVehicleControl with brake limit 1.0 instead of 0.3).
CONTROLLER_FILE = Path(__file__).with_name("carla_assets") / "scenariominer_vehicle_control.py"
CONTROLLER_MODULE = CONTROLLER_FILE.name
VEHICLE_MAX_BRAKE = 1.0
# R40: Tesla Model 3 (and Lincoln, Prius, Mercedes) lock up when braking >= 0.2 below ~5 m/s in CARLA 0.9.16.
VEHICLE_MODEL = "vehicle.audi.a2"
BG_COLORS = ("145,152,162", "210,214,220", "88,96,108", "122,138,128", "62,70,82")
CARLA_READ_ATTEMPTS = 3
logger = logging.getLogger(__name__)


class CarlaTypeUnsupportedError(ValueError):
    """R59: loại tình huống chưa có bản CARLA (FileHeader description bắt đầu bằng loại đó)."""


class CarlaReviewError(Exception):
    """A CARLA error suitable for the reviewer."""

    def __init__(self, message: str, *, code="TOWN05_RENDER_FAILED", infrastructure=False):
        super().__init__(message)
        self.code = code
        self.infrastructure = infrastructure


def _rpc_failure_reason(exc: RuntimeError) -> str | None:
    message = str(exc).lower()
    if any(marker in message for marker in ("time-out", "timeout", "timed out")):
        return "timeout"
    if any(marker in message for marker in ("connection", "failed to connect", "broken pipe", "socket")):
        return "connection"
    if "rpc_error" in message:
        return "rpc"
    return None


def _record_rpc_event(directory: Path, operation: str, attempt: int, status: str, reason: str | None):
    path = directory / "carla_rpc.json"
    evidence = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {
        "version": 1, "attempt_limit": CARLA_READ_ATTEMPTS, "events": [],
    }
    evidence["events"] = evidence["events"][-127:] + [{
        "operation": operation, "attempt": attempt, "status": status, "reason": reason,
        "at": datetime.now(UTC).isoformat(),
    }]
    path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")


def _carla_read(operation: str, read, directory: Path):
    """Retry only transport failures of a read made before starting ScenarioRunner.

    Never wrap world mutations or a running scenario: repeating those could spawn
    duplicate actors, advance time twice, or hide an unconfirmed cleanup.
    """
    for attempt in range(1, CARLA_READ_ATTEMPTS + 1):
        try:
            result = read()
        except RuntimeError as exc:
            reason = _rpc_failure_reason(exc)
            if reason is None:
                raise
            status = "exhausted" if attempt == CARLA_READ_ATTEMPTS else "retrying"
            _record_rpc_event(directory, operation, attempt, status, reason)
            logger.warning("CARLA read %s: %s, attempt %d/%d (%s)",
                           operation, reason, attempt, CARLA_READ_ATTEMPTS, status)
            if status == "exhausted":
                raise
            time.sleep(0.5 * attempt)
        else:
            if attempt > 1:
                _record_rpc_event(directory, operation, attempt, "recovered", None)
            return result


def _carla_snapshot(client, directory: Path, phase: str):
    world = _carla_read(phase + ".world", client.get_world, directory)
    settings = _carla_read(phase + ".settings", world.get_settings, directory)
    actors = _carla_read(phase + ".actors", world.get_actors, directory)
    return world, settings, {actor.id for actor in actors}


_DAYLIGHT = """<GlobalAction><EnvironmentAction><Environment name="ReviewDaylight">
  <TimeOfDay animation="false" dateTime="2020-03-20T12:00:00"/>
  <Weather cloudState="free"><Sun intensity="0.90" azimuth="4.54" elevation="0.65"/>
    <Fog visualRange="100000"/><Precipitation precipitationType="dry" intensity="0"/>
  </Weather><RoadCondition frictionScaleFactor="1.0"/>
</Environment></EnvironmentAction></GlobalAction>"""


def _start_time(trigger) -> float | None:
    """Start of a trigger made only of SimulationTime conditions (one group, AND), else None."""
    if trigger is None:
        return 0.0
    groups = trigger.findall("ConditionGroup")
    if len(groups) != 1:
        return None
    times = []
    for condition in groups[0].findall("Condition"):
        sim = condition.find("./ByValueCondition/SimulationTimeCondition")
        if sim is None or sim.get("rule") not in {"greaterThan", "greaterOrEqual", "equalTo"}:
            return None
        times.append(float(sim.get("value")) + float(condition.get("delay", "0")))
    return max(times, default=0.0)


def _speed_at(knots, t: float) -> float:
    if t <= knots[0][0]:
        return knots[0][1]
    for (ta, va), (tb, vb) in zip(knots, knots[1:]):
        if t <= tb:
            return va if tb <= ta else va + (vb - va) * (t - ta) / (tb - ta)
    return knots[-1][1]


def speed_profile(root, entity: str) -> list[tuple[float, float]] | None:
    """Target speed over simulation time, as esmini plays the entity's AbsoluteSpeedActions.

    ScenarioRunner's ChangeActorTargetSpeed sets the new target as a step, so the vehicle controller
    follows this profile instead (R40). None when an action falls outside what this can reproduce.
    """
    init = root.find(f"./Storyboard/Init/Actions/Private[@entityRef='{entity}']//SpeedAction//AbsoluteTargetSpeed")
    if init is None:
        return None
    changes = []
    for act in root.iter("Act"):
        act_start = _start_time(act.find("StartTrigger"))
        for group in act.findall("ManeuverGroup"):
            if group.find(f"./Actors/EntityRef[@entityRef='{entity}']") is None:
                continue
            for event in group.iter("Event"):
                speed = event.find(".//SpeedAction")
                if speed is None:
                    continue
                event_start = _start_time(event.find("StartTrigger"))
                target = speed.find("./SpeedActionTarget/AbsoluteTargetSpeed")
                dynamics = speed.find("SpeedActionDynamics")
                if act_start is None or event_start is None or target is None or dynamics is None:
                    return None
                changes.append((max(act_start, event_start), float(target.get("value")), dynamics))
    knots = [(0.0, max(float(init.get("value")), 0.0))]
    for start, value, dynamics in sorted(changes, key=lambda change: change[0]):
        value = max(value, 0.0)
        now = _speed_at(knots, start)
        shape, dimension = dynamics.get("dynamicsShape"), dynamics.get("dynamicsDimension")
        amount = float(dynamics.get("value", "0"))
        if shape == "step" or amount <= 0:
            duration = 0.0
        elif shape == "linear" and dimension == "time":
            duration = amount
        elif shape == "linear" and dimension == "rate":
            duration = abs(value - now) / amount
        else:
            return None
        knots = [knot for knot in knots if knot[0] < start] + [(start, now), (start + max(duration, 1e-3), value)]
    return knots


def _vehicle_controller(profile=None) -> ET.Element:
    """Init action for ScenarioRunner. The 1.0 schema and its parser both need the override block."""
    action = ET.Element("PrivateAction")
    controller_action = ET.SubElement(action, "ControllerAction")
    assign = ET.SubElement(controller_action, "AssignControllerAction")
    controller = ET.SubElement(assign, "Controller", name="ScenarioMinerVehicleControl")
    props = ET.SubElement(controller, "Properties")
    ET.SubElement(props, "Property", name="module", value=CONTROLLER_MODULE)
    ET.SubElement(props, "Property", name="max_brake", value=str(VEHICLE_MAX_BRAKE))
    if profile:
        value = " ".join(f"{t:.3f}:{v:.3f}" for t, v in profile)
        ET.SubElement(props, "Property", name="speed_profile", value=value)
    override = ET.SubElement(controller_action, "OverrideControllerValueAction")
    for tag in ("Throttle", "Brake", "Clutch", "ParkingBrake", "SteeringWheel"):
        ET.SubElement(override, tag, active="false", value="0")
    ET.SubElement(override, "Gear", active="false", number="0")
    return action


def write_controller(directory: Path) -> Path:
    """Put the vehicle controller next to the CARLA `.xosc`, where ScenarioRunner looks for it."""
    target = directory / CONTROLLER_MODULE
    shutil.copyfile(CONTROLLER_FILE, target)
    return target


def _drop_entity(root, entity_name: str) -> None:
    """Remove an out-of-bounds background entity cleanly from the compiled XOSC tree."""
    entities = root.find("./Entities")
    if entities is not None:
        for obj in list(entities.findall(f"./ScenarioObject[@name='{entity_name}']")):
            entities.remove(obj)
    actions = root.find("./Storyboard/Init/Actions")
    if actions is not None:
        for private in list(actions.findall(f"./Private[@entityRef='{entity_name}']")):
            actions.remove(private)
    storyboard = root.find("./Storyboard")
    if storyboard is not None:
        for story in list(storyboard.findall("Story")):
            for act in list(story.findall("Act")):
                for group in list(act.findall("ManeuverGroup")):
                    if group.find(f"./Actors/EntityRef[@entityRef='{entity_name}']") is not None:
                        act.remove(group)
                if not act.findall("ManeuverGroup"):
                    story.remove(act)
            if not story.findall("Act"):
                storyboard.remove(story)


def _place_in_town(root, town_map, road: Path) -> None:
    actions = root.find("./Storyboard/Init/Actions")
    ego = actions.find("./Private[@entityRef='Ego']//LanePosition")
    start = float(ego.get("s"))
    crossing = root.find(".//FollowTrajectoryAction") is not None
    lane_map = {-1: 4, -2: 3} if crossing else {-1: 3, -2: 4}

    def town_s(source_s):
        return TOWN_START - (float(source_s) - start)

    # Town05 road 34 runs in the direction of decreasing s on these lanes.
    dropped_bg: list[str] = []
    for private in list(actions.findall("Private")):
        entity_name = private.get("entityRef") or ""
        for position in private.iter("LanePosition"):
            s = town_s(position.get("s"))
            lane_id = int(position.get("laneId"))
            lane = lane_map.get(lane_id)
            if lane is None or town_map.get_waypoint_xodr(TOWN_ROAD, lane, s) is None:
                if entity_name.startswith("Bg"):
                    dropped_bg.append(entity_name)
                    break
                raise CarlaReviewError("Vị trí xuất phát nằm ngoài đoạn đường trình diễn Town05.",
                                       code="TOWN05_PLACEMENT_FAILED")
            position.attrib.update(roadId=str(TOWN_ROAD), laneId=str(lane), s=str(s))
    for name in dropped_bg:
        _drop_entity(root, name)

    if crossing:
        source_lane = ET.parse(road).find(".//right/lane[@id='-1']/width")
        source_lane_center = -float(source_lane.get("a")) / 2
        for position in root.iter("WorldPosition"):
            lane = town_map.get_waypoint_xodr(TOWN_ROAD, 4, town_s(position.get("x")))
            if lane is None:
                raise CarlaReviewError("Vị trí người đi bộ nằm ngoài đoạn đường trình diễn Town05.",
                                       code="TOWN05_PLACEMENT_FAILED")
            origin = lane.transform.location
            right = lane.transform.get_right_vector()
            offset = source_lane_center - float(position.get("y"))
            heading = -math.radians(lane.transform.rotation.yaw) + float(position.get("h", "0"))
            position.attrib.update(
                x=f"{origin.x + right.x * offset:.4f}", y=f"{-origin.y - right.y * offset:.4f}",
                z=f"{origin.z + 0.08:.4f}", h=f"{heading:.6f}",
            )
    root.find("./RoadNetwork/LogicFile").set("filepath", TOWN)


def compile_carla_xosc(source: bytes, *, town_map=None, road: Path | None = None) -> bytes:
    """Translate only the actions emitted by ScenarioMiner's three generators."""
    root = ET.fromstring(source)
    description = root.find("FileHeader").get("description") or ""
    for kind in CARLA_UNSUPPORTED_TYPES:
        if description.startswith(kind):
            raise CarlaTypeUnsupportedError(f"Chưa có bản CARLA cho {kind} (R59).")
    root.find("FileHeader").attrib.update(revMajor="1", revMinor="0")
    root.find("./RoadNetwork/LogicFile").set("filepath", "straight_road.xodr")
    if root.find("ParameterDeclarations") is None:
        root.insert(1, ET.Element("ParameterDeclarations"))
    actions = root.find("./Storyboard/Init/Actions")
    actions.insert(0, ET.fromstring(_DAYLIGHT))

    controllers = []
    bg_index = 0
    for obj in root.findall("./Entities/ScenarioObject"):
        obj_name = obj.get("name") or ""
        is_ego = obj_name == "Ego"
        is_actor = obj_name == "Actor"
        entity = obj.find("Vehicle")
        if entity is None:
            entity = obj.find("Pedestrian")
            entity.set("model", "walker.pedestrian.0001")
        else:
            entity.set("name", VEHICLE_MODEL)
        props = entity.find("Properties")
        if props is None:
            props = ET.SubElement(entity, "Properties")
        if is_ego:
            ET.SubElement(props, "Property", name="type", value="ego_vehicle")
        if entity.tag == "Vehicle":
            if is_ego:
                color = "20,90,220"
            elif is_actor:
                color = "225,45,20"
            else:
                color = BG_COLORS[bg_index % len(BG_COLORS)]
                bg_index += 1
            ET.SubElement(props, "Property", name="color", value=color)
            private = actions.find(f"./Private[@entityRef='{obj_name}']")
            if private is None:
                private = ET.SubElement(actions, "Private", entityRef=obj_name)
            controllers.append((private, obj_name))

    for event in root.iter("Event"):
        if event.get("priority") == "override":
            event.set("priority", "overwrite")

    lane_change = root.find(".//LaneChangeAction")
    if lane_change is not None:
        actor_init = actions.find("./Private[@entityRef='Actor']")
        actor_lane = int(actor_init.find(".//LanePosition").get("laneId"))
        speed = float(actor_init.find(".//AbsoluteTargetSpeed").get("value"))
        dynamics = lane_change.find("LaneChangeActionDynamics")
        distance = max(1.0, speed * float(dynamics.get("value")))
        dynamics.attrib.update(dynamicsShape="linear", dynamicsDimension="distance", value=f"{distance:.3f}")
        lane_target = lane_change.find("LaneChangeTarget")
        absolute = lane_target.find("AbsoluteTargetLane")
        relative = int(absolute.get("value")) - actor_lane
        lane_target.remove(absolute)
        ET.SubElement(lane_target, "RelativeTargetLane", entityRef="Actor", value=str(relative))

    brake = root.find(".//Event[@name='brake']")
    if brake is not None:
        dynamics = brake.find(".//SpeedActionDynamics")
        if dynamics.get("dynamicsDimension") == "rate":
            pre = root.find(".//Event[@name='pre']//AbsoluteTargetSpeed")
            before = float(pre.get("value"))
            after = float(brake.find(".//AbsoluteTargetSpeed").get("value"))
            duration = max(0.05, abs(before - after) / float(dynamics.get("value")))
            dynamics.attrib.update(dynamicsDimension="time", value=f"{duration:.3f}")

    for private, name in controllers:
        private.insert(0, _vehicle_controller(speed_profile(root, name)))

    for follow in root.iter("FollowTrajectoryAction"):
        reference = follow.find("TrajectoryRef")
        if reference is not None:
            trajectory = reference.find("Trajectory")
            follow.remove(reference)
            follow.insert(0, trajectory)
        vertices = follow.findall("./Trajectory/Shape/Polyline/Vertex")
        for vertex in vertices:
            if vertex.get("time") is None:
                vertex.set("time", "0")
        if len(vertices) >= 2:
            origin = vertices[0].find("./Position/WorldPosition")
            next_position = vertices[1].find("./Position/WorldPosition")
            if origin is not None and next_position is not None:
                dx, dy = (float(next_position.get(axis)) - float(origin.get(axis)) for axis in ("x", "y"))
                length = math.hypot(dx, dy)
                if length > 0:
                    # The pedestrian controller normalizes this vector on its first tick, so the first
                    # waypoint must not be the start position.
                    shift = min(length, 1.0) / length
                    origin.set("x", str(float(origin.get("x")) + dx * shift))
                    origin.set("y", str(float(origin.get("y")) + dy * shift))

    # ScenarioRunner treats Storyboard stops as criteria. Bound the movement in each Act.
    stop = root.find("./Storyboard/StopTrigger")
    for act in root.findall("./Storyboard/Story/Act"):
        existing = act.find("StopTrigger")
        if existing is not None and len(existing) == 0:
            act.remove(existing)
            act.append(deepcopy(stop))
    if town_map is not None and road is not None:
        _place_in_town(root, town_map, road)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


_OPENDRIVE_LC_DISTANCE_M = 2.0

# Runtime patches for ScenarioRunner 0.9.16 when running AV2 OpenDRIVE scenarios
# (ported from scripts/road_geometry/carla_run.py without modifying SR installation):
# 1) ChangeActorWaypoints(times=None) crashes on len(None).
# 2) ChangeActorControl re-assigning the active controller resets local_planner to None.
# 3) GlobalRoutePlanner._build_topology crashes on dead-end short AV2 lanes.
_SR_OPENDRIVE_WRAPPER = """import os, runpy, sys
sys.path.insert(0, os.getcwd())
from srunner.scenariomanager.scenarioatomics import atomic_behaviors as ab

_init = ab.ChangeActorWaypoints.__init__
def _patched_waypoints(self, actor, waypoints, times=None, *a, **k):
    _init(self, actor, waypoints, list(times) if times else [None] * len(waypoints), *a, **k)
    if not times:
        self._times = []
ab.ChangeActorWaypoints.__init__ = _patched_waypoints

_upd = ab.ChangeActorControl.update
def _patched_control(self):
    d = getattr(ab.py_trees.blackboard.Blackboard(), "ActorsWithController", None) or {}
    if d.get(self._actor.id) is self._actor_control:
        return ab.py_trees.common.Status.SUCCESS
    return _upd(self)
ab.ChangeActorControl.update = _patched_control

from agents.navigation import global_route_planner as grp
from agents.navigation.local_planner import LocalPlanner as _LP
_extend = _LP._compute_next_waypoints
def _safe_extend(self, k=1):
    if not self._waypoints_queue:
        return
    return _extend(self, k)
_LP._compute_next_waypoints = _safe_extend

_bt = grp.GlobalRoutePlanner._build_topology
def _patched_topology(self):
    real, res = self._wmap, self._sampling_resolution
    def ok(a, b):
        end, w = b.transform.location, a
        if a.transform.location.distance(end) <= res:
            return True
        for _ in range(5000):
            nxt = w.next(res)
            if not nxt:
                return False
            w = nxt[0]
            if w.transform.location.distance(end) <= res:
                return True
        return False
    class _Map:
        def __getattr__(self, n):
            return getattr(real, n)
        def get_topology(self):
            return [(a, b) for a, b in real.get_topology() if ok(a, b)]
    self._wmap = _Map()
    try:
        _bt(self)
    finally:
        self._wmap = real
grp.GlobalRoutePlanner._build_topology = _patched_topology

from srunner.scenariomanager.carla_data_provider import CarlaDataProvider as _CDP
_get_loc = _CDP.get_location
@staticmethod
def _patched_get_location(actor):
    if actor is None:
        return None
    return _get_loc(actor)
_CDP.get_location = _patched_get_location

_lc_init = ab.ChangeActorLateralMotion.initialise
def _patched_lc_init(self):
    _lc_init(self)
    if not self._plan:
        from srunner.tools.scenario_helper import generate_target_waypoint_list_multilane as _gen_ml
        loc = _CDP.get_location(self._actor)
        wp = _CDP.get_map().get_waypoint(loc) if loc is not None else None
        for step in (2.0, 5.0):
            nxt = wp.next(step) if wp is not None else []
            if nxt:
                plan, tid = _gen_ml(
                    nxt[0], self._direction, self._distance_same_lane,
                    self._distance_other_lane, self._distance_lane_change,
                    check=False, lane_changes=self._lane_changes,
                )
                if plan:
                    self._plan, self._target_lane_id = plan, tid
                    self._waypoints = [elem[0].transform for elem in plan]
                    d = getattr(ab.py_trees.blackboard.Blackboard(), "ActorsWithController", None) or {}
                    if self._actor.id in d:
                        d[self._actor.id].update_waypoints(self._waypoints, start_time=self._start_time)
                    break
ab.ChangeActorLateralMotion.initialise = _patched_lc_init

_lc_upd = ab.ChangeActorLateralMotion.update
def _patched_lc_upd(self):
    if not self._plan:
        return ab.py_trees.common.Status.SUCCESS
    return _lc_upd(self)
ab.ChangeActorLateralMotion.update = _patched_lc_upd

from srunner.scenarios.open_scenario import OpenScenario as _OSc
_osc_init = _OSc.__init__
def _patched_osc_init(self, *args, **kwargs):
    if os.getenv("SM_OSC_TIMEOUT"):
        kwargs["timeout"] = float(os.getenv("SM_OSC_TIMEOUT"))
    return _osc_init(self, *args, **kwargs)
_OSc.__init__ = _patched_osc_init

from srunner.tools.openscenario_parser import OpenScenarioParser as _OSP
from scenariominer.pipeline_core.carla_visuals import daylight_weather as _daylight
_parse_weather = _OSP.get_weather_from_env_action
@staticmethod
def _visual_weather(*args, **kwargs):
    weather = _parse_weather(*args, **kwargs)
    weather.carla_weather = _daylight(weather.carla_weather)
    return weather
_OSP.get_weather_from_env_action = _visual_weather

sys.argv = ["scenario_runner.py"] + sys.argv[1:]
runpy.run_path("scenario_runner.py", run_name="__main__")
"""


def _draw_opendrive_lane_markings(carla, world) -> None:
    """Render declared boundaries, rejecting crossings through another lane."""
    import math
    from collections import defaultdict

    model = world.get_map()
    samples = model.generate_waypoints(1.0)
    cells = defaultdict(list)
    for wp in samples:
        loc = wp.transform.location
        cells[(int(loc.x // 8), int(loc.y // 8))].append(wp)

    def interior(point, owner):
        cx, cy = int(point.x // 8), int(point.y // 8)
        for gx in range(cx - 2, cx + 3):
            for gy in range(cy - 2, cy + 3):
                for other in cells[(gx, gy)]:
                    if (other.road_id, other.lane_id) == (owner.road_id, owner.lane_id):
                        continue
                    tf = other.transform
                    if abs(point.z - tf.location.z) > 0.5:
                        continue
                    dx, dy = point.x - tf.location.x, point.y - tf.location.y
                    angle = math.radians(tf.rotation.yaw)
                    along = abs(dx * math.cos(angle) + dy * math.sin(angle))
                    across = abs(-dx * math.sin(angle) + dy * math.cos(angle))
                    if along <= 0.8 and across < other.lane_width / 2 - 0.25:
                        return True
        return False

    seen = set()
    for wp in samples:
        for nxt in wp.next(1.0):
            if (wp.road_id, wp.lane_id, wp.section_id) != (nxt.road_id, nxt.lane_id, nxt.section_id):
                continue
            for side, sign in (("left", -1), ("right", 1)):
                mark = getattr(wp, side + "_lane_marking", None)
                if mark is None:
                    continue
                kind = str(mark.type).split(".")[-1].lower()
                if kind not in ("solid", "broken"):
                    continue
                if kind == "broken" and int(wp.s) % 6 >= 3:
                    continue
                points = []
                for sample in (wp, nxt):
                    tf = sample.transform
                    right = tf.get_right_vector()
                    points.append(carla.Location(
                        x=tf.location.x + right.x * sample.lane_width * sign / 2,
                        y=tf.location.y + right.y * sample.lane_width * sign / 2,
                        z=tf.location.z + 0.045))
                midpoint = carla.Location(x=(points[0].x + points[1].x) / 2,
                                         y=(points[0].y + points[1].y) / 2,
                                         z=(points[0].z + points[1].z) / 2)
                if any(interior(p, wp) for p in (*points, midpoint)):
                    continue
                key = tuple(sorted((round(p.x, 1), round(p.y, 1), round(p.z, 1)) for p in points))
                if key in seen:
                    continue
                seen.add(key)
                yellow = str(mark.color).split(".")[-1].lower() == "yellow"
                color = carla.Color(245, 195, 35) if yellow else carla.Color(230, 230, 230)
                world.debug.draw_line(*points, thickness=max(0.05, min(float(mark.width), 0.2)),
                                      color=color, life_time=180)


def _prune_opendrive_bg_actors(root: ET.Element, client, world, scenario_path: Path, runner: Path) -> bool:
    """Drop optional Bg* vehicles whose ScenarioRunner spawn point overlaps another actor on OpenDriveMap."""
    runner_str = str(runner)
    if runner_str not in sys.path:
        sys.path.insert(0, runner_str)
    from srunner.scenarioconfigs.openscenario_configuration import OpenScenarioConfiguration
    from srunner.scenariomanager.carla_data_provider import CarlaDataProvider

    CarlaDataProvider.set_client(client)
    CarlaDataProvider.set_world(world)
    cfg = OpenScenarioConfiguration(str(scenario_path), client, {})

    occupied: list[tuple[float, float]] = []
    for actor in (*cfg.ego_vehicles, *cfg.other_actors):
        if not actor.rolename.startswith("Bg") and actor.transform is not None:
            loc = actor.transform.location
            occupied.append((float(loc.x), float(loc.y)))

    import carla as _carla

    dropped: list[str] = []
    for actor in cfg.other_actors:
        if not actor.rolename.startswith("Bg"):
            continue
        if actor.transform is None:
            dropped.append(actor.rolename)
            continue
        loc = actor.transform.location
        xy = (float(loc.x), float(loc.y))
        hit = world.ground_projection(
            _carla.Location(x=xy[0], y=xy[1], z=float(loc.z) + 2.0), 5.0,
        )
        if hit is None or any(math.hypot(xy[0] - ox, xy[1] - oy) < 6.5 for ox, oy in occupied):
            dropped.append(actor.rolename)
        else:
            occupied.append(xy)
    for name in dropped:
        _drop_entity(root, name)
    return bool(dropped)


def _route_from_trajectory(follow: ET.Element) -> ET.Element:
    """Convert vehicle FollowTrajectoryAction into AssignRouteAction so R40 speed_profile controls speed."""
    assign = ET.Element("AssignRouteAction")
    route = ET.SubElement(assign, "Route", name="from_trajectory", closed="false")
    for pos in follow.iter("WorldPosition"):
        wp = ET.SubElement(route, "Waypoint", routeStrategy="shortest")
        ET.SubElement(wp, "Position").append(pos)
    return assign


def compile_carla_opendrive_c2_xosc(source_bytes: bytes) -> bytes:
    """Compile an AV2 road-geometry c2 OpenSCENARIO 1.3 file to OpenSCENARIO 1.0 for CARLA OpenDriveMap."""
    masked = source_bytes.decode("utf-8").replace("LaneChangeAction", "LaneChangeActionTMP").encode("utf-8")
    compiled = compile_carla_xosc(masked).decode("utf-8").replace("LaneChangeActionTMP", "LaneChangeAction")
    root = ET.fromstring(compiled)
    root.find("./RoadNetwork/LogicFile").set("filepath", "OpenDriveMap")
    for lc in root.iter("LaneChangeAction"):
        lc.attrib.pop("targetLaneOffset", None)
        dynamics = lc.find("LaneChangeActionDynamics")
        if dynamics is not None:
            dynamics.attrib.update(
                dynamicsShape="linear",
                dynamicsDimension="distance",
                value=f"{_OPENDRIVE_LC_DISTANCE_M:.1f}",
            )
    # CARLA/ScenarioRunner positive lane offset is to the RIGHT, opposite of OpenSCENARIO/esmini.
    for pos in root.iter("LanePosition"):
        if pos.get("offset") is not None:
            pos.set("offset", str(-float(pos.get("offset"))))
    for tgt in root.iter("AbsoluteTargetLaneOffset"):
        tgt.set("value", str(-float(tgt.get("value"))))
    vehicles = {o.get("name") for o in root.iter("ScenarioObject") if o.find("Vehicle") is not None}
    for group in root.iter("ManeuverGroup"):
        ref = group.find("./Actors/EntityRef")
        if ref is None or ref.get("entityRef") not in vehicles:
            continue
        for routing in group.iter("RoutingAction"):
            follow = routing.find("FollowTrajectoryAction")
            if follow is not None:
                routing.remove(follow)
                routing.append(_route_from_trajectory(follow))
    # ScenarioRunner 0.9.16's OpenScenarioConfiguration iterates over EVERY <Position> inside
    # <Init><Actions><Private> (including AssignRouteAction waypoints!) and keeps the LAST one as
    # the actor's spawn transform. Move TeleportAction to the end of each <Private> so the real
    # start pose always wins.
    init_actions = root.find("./Storyboard/Init/Actions")
    if init_actions is not None:
        for private in init_actions.findall("Private"):
            teleports = [pa for pa in list(private.findall("PrivateAction")) if pa.find("TeleportAction") is not None]
            for pa in teleports:
                private.remove(pa)
                private.append(pa)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _camera(carla, world, ego, view: str):
    blueprint = world.get_blueprint_library().find("sensor.camera.rgb")
    source_road = str(getattr(world.get_map(), "name", "")).rsplit("/", 1)[-1] == "OpenDriveMap"
    for key, value in {
        "image_size_x": str(WIDTH), "image_size_y": str(HEIGHT), "fov": "89",
        "sensor_tick": "0.0", "bloom_intensity": "0",
        "lens_flare_intensity": "0", "motion_blur_intensity": "0",
        # Use the same bounded metering and neutral white balance for every view.
        # Explicit compensation avoids the platform-dependent CARLA default.
        "exposure_mode": "histogram", "exposure_compensation": "-0.1",
        "exposure_min_bright": "9.5" if source_road else "11",
        "exposure_max_bright": "9.5" if source_road else "11",
        "gamma": "2.2", "temp": "6500", "tint": "0",
    }.items():
        if blueprint.has_attribute(key):
            blueprint.set_attribute(key, value)
    transforms = {
        "chase": carla.Transform(carla.Location(x=-9, z=4.5), carla.Rotation(pitch=-17)),
        "driver": carla.Transform(carla.Location(x=1.35, z=1.35), carla.Rotation()),
        "top": carla.Transform(carla.Location(z=25), carla.Rotation(pitch=-90)),
    }
    if view not in transforms:
        raise CarlaReviewError("Góc camera CARLA không được hỗ trợ.")
    return world.spawn_actor(
        blueprint, transforms[view], attach_to=ego, attachment_type=carla.AttachmentType.Rigid,
    )


def _close_cameras(cameras) -> bool:
    """Try both operations on every acquired camera, even if one operation fails."""
    failed = False
    for camera in cameras:
        try:
            camera.stop()
        except Exception:
            failed = True
        try:
            if camera.destroy() is False:
                failed = True
        except Exception:
            failed = True
    cameras.clear()
    return failed


def _capture(carla, client, args, runner: Path, directory: Path, duration: float):
    from PIL import Image

    from .review_physics import Telemetry, TelemetryCleanupError

    frames: dict[str, dict[int, tuple[float, bytes]]] = {view: {} for view in CAMERA_VIEWS}
    lock = threading.Lock()
    cameras = []
    cleanup_error = False
    telemetry = None
    owned = set()
    capture_start = [None]
    capture_window = min(max(duration + 1.5, 1.0), MAX_CAPTURE_SECONDS)
    max_frames = int(capture_window * FPS) + 2
    try:
        original_world, original_settings, original = _carla_snapshot(client, directory, "capture")
    except RuntimeError as exc:
        raise CarlaReviewError("Worker mất kết nối CARLA trước khi bắt đầu ghi hình.", infrastructure=True) from exc
    deadline = time.monotonic() + 110

    def save(view):
        def capture(sample):
            timestamp = float(sample.timestamp)
            frame_number = int(sample.frame)
            with lock:
                start = capture_start[0]
                if start is not None and timestamp - start > capture_window:
                    return
                if len(frames[view]) >= max_frames:
                    return
            # Encode outside the shared lock. CARLA's raw sample buffer is copied
            # before returning from the callback, and the JPEG queues stay bounded.
            image = Image.frombytes("RGB", (WIDTH, HEIGHT), bytes(sample.raw_data), "raw", "BGRX")
            jpeg = io.BytesIO()
            image.save(jpeg, format="JPEG", quality=86)
            encoded = jpeg.getvalue()
            with lock:
                if capture_start[0] is None:
                    capture_start[0] = timestamp
                if timestamp - capture_start[0] <= capture_window and len(frames[view]) < max_frames:
                    frames[view][frame_number] = (timestamp, encoded)

        return capture

    with (directory / "carla.log").open("wb") as log, subprocess.Popen(
        args, cwd=runner, stdout=log, stderr=subprocess.STDOUT,
    ) as process:
        try:
            while process.poll() is None and time.monotonic() < deadline:
                error = _capture_log_error(_runner_log_tail(directory / "carla.log"))
                if error is not None:
                    raise error
                try:
                    world = client.get_world()
                    spawned = [
                        actor for actor in world.get_actors()
                        if (world.id != original_world.id or actor.id not in original)
                        and actor.type_id.startswith(("vehicle.", "walker."))
                    ]
                    for actor in spawned:
                        role = actor.attributes.get("role_name") or ""
                        if role in {"Ego", "Actor", "Obstacle"} or role.startswith("Bg"):
                            owned.add(actor.id)
                    actors = {
                        actor.attributes.get("role_name"): actor for actor in spawned
                        if actor.attributes.get("role_name") in {"Ego", "Actor"}
                    }
                    if actors.keys() >= {"Ego", "Actor"}:
                        try:
                            telemetry = Telemetry(world, actors, carla)
                            for view in CAMERA_VIEWS:
                                cameras.append(_camera(carla, world, actors["Ego"], view))
                            for view, camera in zip(CAMERA_VIEWS, cameras, strict=True):
                                camera.listen(save(view))
                        except RuntimeError as exc:
                            # Even failure on the first camera is an infrastructure error.
                            # Do not retry this block and leak telemetry subscriptions.
                            cleanup_error = _close_cameras(cameras) or cleanup_error
                            cleanup_error = isinstance(exc, TelemetryCleanupError) or cleanup_error
                            raise CarlaReviewError("CARLA không khởi tạo được bộ ghi hình/telemetry.",
                                                   infrastructure=True) from exc
                        break
                except RuntimeError:
                    if cameras:
                        raise CarlaReviewError("CARLA không khởi tạo được đủ ba camera.", infrastructure=True)
                    # A map can disappear between get_world and get_actors.
                    pass
                time.sleep(0.05)
            while process.poll() is None:
                error = _capture_log_error(_runner_log_tail(directory / "carla.log"))
                if error is not None:
                    raise error
                if time.monotonic() >= deadline:
                    raise subprocess.TimeoutExpired(args, 110)
                time.sleep(0.1)
            returncode = process.wait(timeout=1)
            log.flush()
            log_text = _runner_log_tail(directory / "carla.log").lower()
            error = _capture_log_error(log_text)
            if error is not None:
                raise error
            incompatible = any(x in log_text for x in ("not all actors were spawned", "unable to add actors", "couldn't perform the expected lane change"))
            infrastructure = any(x in log_text for x in ("timeout", "time-out", "connection", "importerror", "modulenotfounderror", "typeerror", "attributeerror", "camera"))
            if incompatible and not infrastructure:
                raise CarlaReviewError("Không khởi tạo/chạy được actor trên Town05.", code="TOWN05_PLACEMENT_FAILED")
            if returncode:
                raise CarlaReviewError("ScenarioRunner dừng trước khi CARLA chạy xong kịch bản.")
        except subprocess.TimeoutExpired as exc:
            raise CarlaReviewError("CARLA chưa chạy xong trong thời gian cho phép.") from exc
        finally:
            cleanup_error = _close_cameras(cameras) or cleanup_error
            if telemetry is not None:
                try:
                    telemetry.close()
                except Exception:
                    cleanup_error = True
                try:
                    telemetry.write(directory)
                except Exception:
                    pass  # Missing telemetry is inconclusive, not a video failure.
            if process.poll() is None:
                try:
                    process.kill()
                    process.wait(timeout=10)
                except (OSError, subprocess.TimeoutExpired):
                    cleanup_error = True
            try:
                world = client.get_world()
                # Fast Init failures can create and abandon an actor between capture polls.
                # Only clean actors introduced by this invocation, never pre-existing actors.
                owned.update(actor.id for actor in world.get_actors()
                             if (world.id != original_world.id or actor.id not in original)
                             and actor.type_id.startswith(("vehicle.", "walker."))
                             and (actor.attributes.get("role_name") in {"Ego", "Actor"}
                                  or (actor.attributes.get("role_name") or "").startswith("Bg")))
                carla_actors = [carla.command.DestroyActor(actor.id)
                                for actor in world.get_actors() if actor.id in owned]
                if carla_actors:
                    responses = client.apply_batch_sync(carla_actors, False)
                    if any(response.error for response in responses):
                        cleanup_error = True
            except RuntimeError:
                cleanup_error = True
            try:
                original_world.apply_settings(original_settings)
            except RuntimeError:
                cleanup_error = True
            if cleanup_error:
                (directory / "recovery_required").touch()

    with lock:
        shared_frames = set.intersection(*(set(frames[view]) for view in CAMERA_VIEWS))
        if len(shared_frames) < 2:
            counts = ", ".join(f"{view}: {len(frames[view])}" for view in CAMERA_VIEWS)
            raise CarlaReviewError(
                f"CARLA ghi được {len(shared_frames)} frame chung ({counts}). "
                "Cần ít nhất 2 frame chung để đồng bộ ba góc."
            )
        aligned = {view: [] for view in CAMERA_VIEWS}
        for frame_number in sorted(shared_frames):
            samples = [frames[view][frame_number] for view in CAMERA_VIEWS]
            timestamps = [sample[0] for sample in samples]
            if max(timestamps) - min(timestamps) > 0.05:
                raise CarlaReviewError("Frame camera CARLA không cùng thời điểm mô phỏng.")
            timestamp = sum(timestamps) / len(timestamps)
            for view, (_, jpeg) in zip(CAMERA_VIEWS, samples, strict=True):
                aligned[view].append((timestamp, jpeg))

    reference = aligned["chase"]
    if reference[-1][0] - reference[0][0] < max(0.25, duration - 1.0):
        raise CarlaReviewError("CARLA không ghi đủ video đồng bộ cho thời lượng kịch bản.")
    return aligned


def _write_video(frames, output: Path, ffmpeg: str) -> None:
    with tempfile.TemporaryDirectory(prefix="scenariominer-camera-") as temp:
        sequence = Path(temp) / "frames.mjpg"
        start = frames[0][0]
        count = int((frames[-1][0] - start) * FPS) + 1
        index = 0
        with sequence.open("wb") as stream:
            for tick in range(count):
                while index + 1 < len(frames) and frames[index + 1][0] <= start + tick / FPS:
                    index += 1
                stream.write(frames[index][1])
        subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-f", "mjpeg",
             "-framerate", str(FPS), "-i", str(sequence),
             "-an", "-c:v", "libx264", "-crf", "24", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(output)],
            check=True, capture_output=True, timeout=80,
        )


def _prepare_carla_scenario(xosc: Path, road: Path, directory: Path, *, source_road=False):
    """Compile and validate with the same Town05/ScenarioRunner inputs used by video jobs."""
    try:
        import carla
        import xmlschema
    except ImportError as exc:
        raise CarlaReviewError("Worker thiếu thư viện CARLA/kiểm tra XML.", infrastructure=True) from exc

    root = os.getenv("SCENARIO_RUNNER_ROOT")
    if not root or not (Path(root) / "scenario_runner.py").is_file():
        raise CarlaReviewError("Worker chưa có ScenarioRunner để kiểm chứng Town05.", infrastructure=True)
    runner = Path(root)
    host = os.getenv("CARLA_HOST", "host.docker.internal")
    try:
        port = int(os.getenv("CARLA_PORT", "2000"))
    except ValueError as exc:
        raise CarlaReviewError("Cấu hình cổng CARLA không hợp lệ.", infrastructure=True) from exc
    scenario = directory / "carla.xosc"
    try:
        client = carla.Client(host, port)
        client.set_timeout(8)
        version = _carla_read("connect.version", client.get_server_version, directory)
        if version != "0.9.16":
            raise CarlaReviewError("Runner này cần máy chủ CARLA 0.9.16.", infrastructure=True)
        world = _carla_read("connect.world", client.get_world, directory)
        settings = _carla_read("connect.settings", world.get_settings, directory)
    except RuntimeError as exc:
        raise CarlaReviewError(
            "Worker không kết nối được máy chủ CARLA đã cấu hình. "
            "Kiểm tra CARLA_HOST/CARLA_PORT và log của dịch vụ CARLA.", infrastructure=True,
        ) from exc
    if settings.no_rendering_mode:
        raise CarlaReviewError("CARLA đang tắt kết xuất. Bật kết xuất để chạy Town05.", infrastructure=True)
    logical_file = next(
        (p for p in (xosc.parent / "logical.json", xosc.parent.parent / "logical.json") if p.is_file()),
        None,
    )
    logical_data = None
    if logical_file is not None:
        try:
            parsed = json.loads(logical_file.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                logical_data = parsed
        except (OSError, ValueError):
            logical_data = None
    is_av2_c2 = isinstance(logical_data, dict) and logical_data.get("road_geometry") == "av2_c2"

    try:
        if source_road:
            client.set_timeout(120)
            road_xml = road.read_text(encoding="utf-8")
            idx = road_xml.find("<OpenDRIVE")
            if idx > 0:
                road_xml = road_xml[idx:]
            world = client.generate_opendrive_world(
                road_xml,
                carla.OpendriveGenerationParameters(
                    vertex_distance=2.0,
                    max_road_length=50.0,
                    wall_height=0.0,
                    additional_width=10.0,
                    smooth_junctions=True,
                    enable_mesh_visibility=True,
                ),
            )
            if world.get_map().name.rsplit("/", 1)[-1] != "OpenDriveMap":
                raise CarlaReviewError("Không tải được đường OpenDRIVE nguồn.", infrastructure=True)
            town_map = None
        else:
            world = _load_review_world(client)
            town_map = world.get_map()
        client.set_timeout(8)
    except RuntimeError as exc:
        msg = "Không tải được bản đồ OpenDRIVE trong CARLA." if source_road else "Không tải được bản đồ Town05 trong CARLA."
        raise CarlaReviewError(msg, infrastructure=True) from exc
    try:
        src_bytes = xosc.read_bytes()
        src_road = road
        if is_av2_c2 and not source_road:
            from .xosc_gen import ROAD_FILE_NAME, build_xosc, write_road

            compat_dir = directory / "_carla_compat"
            compat_dir.mkdir(exist_ok=True)
            src_road = write_road(compat_dir)
            compat_xosc = compat_dir / "scenario.xosc"
            build_xosc(logical_data, road_file=ROAD_FILE_NAME).write_xml(str(compat_xosc))
            src_bytes = compat_xosc.read_bytes()
        if source_road and is_av2_c2:
            compiled = compile_carla_opendrive_c2_xosc(src_bytes)
        else:
            compiled = compile_carla_xosc(src_bytes, town_map=town_map, road=src_road)
            if source_road:
                document = ET.fromstring(compiled)
                document.find("./RoadNetwork/LogicFile").set("filepath", "OpenDriveMap")
                compiled = ET.tostring(document, encoding="utf-8", xml_declaration=True)
        scenario.write_bytes(compiled)
        if source_road:
            document = ET.fromstring(compiled)
            if _prune_opendrive_bg_actors(document, client, world, scenario, runner):
                compiled = ET.tostring(document, encoding="utf-8", xml_declaration=True)
                scenario.write_bytes(compiled)
    except (AttributeError, KeyError, TypeError, ValueError, ET.ParseError) as exc:
        raise CarlaReviewError("Không chuyển được kịch bản sang OpenSCENARIO 1.0 cho CARLA.",
                               code="TOWN05_COMPILE_FAILED") from exc
    except RuntimeError as exc:
        raise CarlaReviewError("CARLA RPC lỗi trong lúc compile vị trí Town05.", infrastructure=True) from exc
    except OSError as exc:
        raise CarlaReviewError("Không đọc/ghi được file kiểm chứng Town05.", infrastructure=True) from exc
    try:
        schema = xmlschema.XMLSchema(str(runner / "srunner/openscenario/OpenSCENARIO.xsd"))
    except (OSError, xmlschema.XMLSchemaException) as exc:
        raise CarlaReviewError("Bộ cài ScenarioRunner thiếu hoặc hỏng schema OpenSCENARIO.",
                               infrastructure=True) from exc
    try:
        schema.validate(str(scenario))
    except xmlschema.XMLSchemaException as exc:
        raise CarlaReviewError("Không chuyển được kịch bản sang OpenSCENARIO 1.0 cho CARLA.",
                               code="TOWN05_COMPILE_FAILED") from exc
    try:
        write_controller(directory)
        if source_road:
            runner_entry = directory / "_sr_opendrive_wrapper.py"
            runner_entry.write_text(_SR_OPENDRIVE_WRAPPER, encoding="utf-8")
        else:
            runner_entry = runner / "scenario_runner.py"
    except OSError as exc:
        raise CarlaReviewError("Không chép được controller xe cho ScenarioRunner.", infrastructure=True) from exc
    sr_timeout = "40"
    if source_road:
        stop_cond = ET.fromstring(compiled).find("./Storyboard/StopTrigger//SimulationTimeCondition")
        if stop_cond is not None and stop_cond.get("value"):
            sr_timeout = str(max(10, int(math.ceil(float(stop_cond.get("value")) + 2.0))))
        wrapper_text = f"import os\nos.environ['SM_OSC_TIMEOUT'] = {sr_timeout!r}\n" + _SR_OPENDRIVE_WRAPPER
        runner_entry.write_text(wrapper_text, encoding="utf-8")
    args = [sys.executable, "-B", "-u", str(runner_entry), "--host", host,
            "--port", str(port), "--trafficManagerPort", "8050",
            "--openscenario", str(scenario), "--sync", "--timeout", "40"]
    return carla, client, args, runner, version


def _runner_log_tail(path: Path) -> str:
    if not path.is_file():
        return ""
    with path.open("rb") as stream:
        stream.seek(max(0, path.stat().st_size - 65536))
        return stream.read().decode("utf-8", errors="replace")


def _capture_log_error(log_text: str) -> CarlaReviewError | None:
    lowered = log_text.lower()
    if "traceback (most recent call last):" in lowered:
        return CarlaReviewError(
            "ScenarioRunner phát sinh exception; xem carla.log của job.",
            code="CARLA_RUNNER_EXCEPTION", infrastructure=True)
    if "watchdog exception" in lowered or "watchdog timeout" in lowered:
        return CarlaReviewError(
            "ScenarioRunner watchdog đã dừng mô phỏng; xem carla.log của job.",
            code="CARLA_RUNNER_WATCHDOG", infrastructure=True)
    return None


def _preflight_log_error(log_text: str) -> CarlaReviewError | None:
    lowered = log_text.lower()
    if any(marker in lowered for marker in (
        "modulenotfounderror:", "importerror:", "connection refused", "connection reset",
        "failed to connect", "rpc::rpc_error", "time-out of", "timeout while connecting",
    )):
        return CarlaReviewError("ScenarioRunner/CARLA gặp lỗi hạ tầng trong preflight.", infrastructure=True)
    if any(marker in lowered for marker in (
        "not all actors were spawned", "unable to add actors", "unable to spawn", "failed to spawn",
    )):
        return CarlaReviewError("Không khởi tạo được Ego/Actor tại vị trí Init trên Town05.",
                                code="TOWN05_ACTOR_INIT_FAILED")
    if any(marker in lowered for marker in (
        "the scenario cannot be loaded", "failed to run scenario", "scenario manager: terminated due to failure",
    )):
        return CarlaReviewError("ScenarioRunner không chạy hết kịch bản preflight trên Town05.",
                                code="TOWN05_RUNTIME_FAILED")
    return None


def preflight_carla(xosc: Path, road: Path, duration: float, directory: Path) -> dict:
    """Run a real Town05 scenario without sensors, video encoding or physics telemetry."""
    carla, client, args, runner, version = _prepare_carla_scenario(xosc, road, directory)
    try:
        _, original_settings, initial_ids = _carla_snapshot(client, directory, "preflight")
    except RuntimeError as exc:
        raise CarlaReviewError("Worker mất kết nối CARLA trước khi bắt đầu preflight.",
                               infrastructure=True) from exc
    owned: set[int] = set()
    process = None
    started = time.monotonic()
    # A timeout is treated as infrastructure, not a candidate rejection: without
    # a completed ScenarioRunner process we cannot distinguish a hung runner/world.
    deadline = started + max(110.0, duration * 4.0 + 30.0)
    return_code = None
    cleanup_error = False

    def collect_new_actors(world):
        for actor in world.get_actors():
            role = actor.attributes.get("role_name") or ""
            if actor.id not in initial_ids and actor.type_id.startswith(("vehicle.", "walker.")) \
                    and (role in {"Ego", "Actor"} or role.startswith("Bg")):
                owned.add(actor.id)

    try:
        log_path = directory / "carla.log"
        with log_path.open("wb") as log:
            try:
                process = subprocess.Popen(args, cwd=runner, stdout=log, stderr=subprocess.STDOUT)
            except OSError as exc:
                raise CarlaReviewError("ScenarioRunner không khởi động được.", infrastructure=True) from exc
            while process.poll() is None:
                # ScenarioRunner can leave its watchdog alive after a failed
                # spawn. Reject that candidate before it becomes a timeout.
                error = _preflight_log_error(_runner_log_tail(log_path))
                if error is not None:
                    raise error
                if time.monotonic() >= deadline:
                    raise CarlaReviewError("ScenarioRunner không hoàn tất preflight trong thời gian cho phép.",
                                           infrastructure=True)
                try:
                    collect_new_actors(client.get_world())
                except RuntimeError as exc:
                    raise CarlaReviewError("Mất kết nối CARLA trong lúc chạy preflight.",
                                           infrastructure=True) from exc
                time.sleep(0.2)
            return_code = process.returncode
    finally:
        if process is not None and process.poll() is None:
            try:
                process.kill()
                process.wait()
            except OSError:
                cleanup_error = True
        try:
            world = client.get_world()
            collect_new_actors(world)
            actors = [actor for actor in world.get_actors() if actor.id in owned]
            if actors:
                responses = client.apply_batch_sync([carla.command.DestroyActor(actor.id) for actor in actors], False)
                cleanup_error = cleanup_error or any(response.error for response in responses)
        except RuntimeError:
            cleanup_error = True
        try:
            client.get_world().apply_settings(original_settings)
        except RuntimeError:
            cleanup_error = True
        if cleanup_error:
            (directory / "recovery_required").touch()
            raise CarlaReviewError("Không xác nhận được cleanup CARLA sau preflight.", infrastructure=True)

    elapsed = round(time.monotonic() - started, 3)
    log_path = directory / "carla.log"
    log_tail = _runner_log_tail(log_path)
    if log_path.is_file():
        # Keep only a bounded diagnostic tail in the durable candidate evidence.
        log_path.write_text(log_tail[-16384:], encoding="utf-8")
    error = _preflight_log_error(log_tail)
    if error is not None:
        raise error
    if return_code != 0:
        raise CarlaReviewError("ScenarioRunner không chạy hết kịch bản preflight trên Town05.",
                               code="TOWN05_RUNTIME_FAILED")
    return {"status": "passed", "return_code": return_code, "elapsed_seconds": elapsed,
            "runner": "ScenarioRunner", "map": TOWN, "carla_version": version,
            "capture": False, "telemetry": False}


def _load_review_world(client):
    """A load RPC can time out even though CARLA finishes switching maps."""
    try:
        client.set_timeout(60)
        world = client.get_world()
        if world.get_map().name.rsplit("/", 1)[-1] != TOWN:
            try:
                world = client.load_world(TOWN)
            except RuntimeError:
                # Do not issue another load: it would restart a completed switch.
                client.set_timeout(8)
                world = client.get_world()
        if world.get_map().name.rsplit("/", 1)[-1] != TOWN:
            raise CarlaReviewError("CARLA chưa tải xong Town05. Đợi bản đồ sẵn sàng rồi chạy lại.",
                                   infrastructure=True)
        return world
    except RuntimeError as exc:
        raise CarlaReviewError("CARLA chưa tải xong Town05 hoặc mất kết nối khi đổi bản đồ. Đợi rồi chạy lại.",
                               infrastructure=True) from exc
    finally:
        client.set_timeout(8)


def render_carla(xosc: Path, road: Path, duration: float, directory: Path, *, allow_fallback=False) -> None:
    try:
        _render_carla_once(xosc, road, duration, directory)
    except CarlaReviewError as exc:
        if not allow_fallback or exc.code != "TOWN05_PLACEMENT_FAILED" or (directory / "recovery_required").exists():
            raise
        for name in ("carla.log", "carla.xosc", "telemetry.json", "control_log.csv"):
            path = directory / name
            if path.exists():
                path.replace(directory / ("town05-" + name))
        _render_carla_once(xosc, road, duration, directory, source_road=True, fallback_reason=str(exc))


def render_carla_opendrive(xosc: Path, road: Path, duration: float, directory: Path) -> None:
    """Render directly on the scenario's source OpenDRIVE road network (OpenDriveMap) without Town05."""
    _render_carla_once(xosc, road, duration, directory, source_road=True)


def _render_carla_once(xosc: Path, road: Path, duration: float, directory: Path, *,
                       source_road=False, fallback_reason=None) -> None:
    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise CarlaReviewError("Worker thiếu thư viện ghi video.", infrastructure=True) from exc

    if source_road:
        carla, client, args, runner, version = _prepare_carla_scenario(xosc, road, directory, source_road=True)
    else:
        carla, client, args, runner, version = _prepare_carla_scenario(xosc, road, directory)
    stage = Path(tempfile.mkdtemp(prefix=".carla-capture-", dir=directory))
    outputs = {view: directory / filename for view, filename in CAMERA_FILES.items()}
    manifest_path = directory / "manifest.json"
    success = False
    from .carla_visuals import VisualLayer

    visuals = VisualLayer(directory)
    try:
        if source_road:
            from .carla_visuals import daylight_weather

            # Match the OSC parser's dry weather before any cameras exist.
            # Otherwise their first frames see the map's default sky and then
            # jump to a different sun/brightness when Init sets weather.
            weather = carla.WeatherParameters()
            weather.wind_intensity = 30.0
            weather.fog_distance = 100000.0
            client.get_world().set_weather(daylight_weather(weather))
        visual_config = os.getenv("CARLA_OPENDRIVE_VISUAL_CONFIG")
        builtin_dressing = not visual_config and os.getenv("CARLA_OPENDRIVE_DRESSING", "true") == "true"
        if source_road and builtin_dressing:
            from .carla_visuals import apron_config

            trajectory = xosc.with_name("trajectory.json")
            if trajectory.is_file():
                config = apron_config(carla, client.get_world(), road, trajectory)
                visual_config = directory / "visual_config.json"
                visual_config.write_text(json.dumps(config), encoding="utf-8")
        if source_road and visual_config:
            visuals.apply(carla, client.get_world(), road, visual_config)
            if builtin_dressing and os.getenv("CARLA_OPENDRIVE_SURROUNDINGS", "true") == "true":
                trajectory = xosc.with_name("trajectory.json")
                if trajectory.is_file():
                    visuals.apply_surroundings(carla, client.get_world(), road, trajectory)
        if source_road:
            _draw_opendrive_lane_markings(carla, client.get_world())
        frames = _capture(carla, client, args, runner, directory, duration)
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        staged_outputs = {view: stage / filename for view, filename in CAMERA_FILES.items()}
        for view in CAMERA_VIEWS:
            _write_video(frames[view], staged_outputs[view], ffmpeg)
            if not staged_outputs[view].is_file() or staged_outputs[view].stat().st_size < 1024:
                raise CarlaReviewError("CARLA ghi thiếu một video camera.")
        start_time = frames["chase"][0][0]
        end_time = frames["chase"][-1][0]
        manifest = {
            "manifest_version": 1,
            "simulator": "carla",
            "map": "OpenDriveMap" if source_road else TOWN,
            "map_mode": "opendrive" if source_road else "town05",
            "map_fallback_reason": fallback_reason,
            "visual_version": "opendrive-scenery-v7" if source_road else None,
            "visual_lighting": {"preset": "clear-daylight-v2", "sun_altitude": 15, "sun_azimuth": 140,
                                "cloudiness": 22, "scattering_intensity": 1,
                                "exposure_ev": 9.5} if source_road else None,
            "carla_version": version,
            "fps": FPS,
            "width": WIDTH,
            "height": HEIGHT,
            "duration_seconds": round(end_time - start_time, 3),
            "simulation_start_seconds": round(start_time, 3),
            "simulation_end_seconds": round(end_time, 3),
            "views": list(CAMERA_VIEWS),
            "artifacts": CAMERA_FILES,
        }
        staged_manifest = stage / "manifest.json"
        staged_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        for view in CAMERA_VIEWS:
            staged_outputs[view].replace(outputs[view])
        staged_manifest.replace(manifest_path)
        success = True
    except CarlaReviewError:
        raise
    except (OSError, RuntimeError, ValueError, AttributeError, subprocess.SubprocessError) as exc:
        raise CarlaReviewError("Không ghi được đủ video cho ba góc CARLA.", infrastructure=True) from exc
    finally:
        if not success:
            for artifact in (*outputs.values(), manifest_path):
                artifact.unlink(missing_ok=True)
        # Videos were atomically moved out of the staging directory on success.
        shutil.rmtree(stage, ignore_errors=True)
        try:
            visuals.close()
        except RuntimeError as exc:
            raise CarlaReviewError("Không xác nhận được cleanup visual assets CARLA.", infrastructure=True) from exc
