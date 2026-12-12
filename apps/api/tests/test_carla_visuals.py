import hashlib
import json
from types import SimpleNamespace

import pytest
from scenariominer.pipeline_core.carla_visuals import VisualLayer, apron_config, plan


def test_daylight_sets_sky_without_changing_precipitation():
    from scenariominer.pipeline_core.carla_visuals import daylight_weather

    weather = SimpleNamespace(precipitation=0, wetness=0, fog_density=0)
    assert daylight_weather(weather) is weather
    assert weather.scattering_intensity == 1
    assert weather.sun_altitude_angle == 15
    assert weather.sun_azimuth_angle == 140
    assert weather.cloudiness == 22
    assert weather.precipitation == weather.wetness == weather.fog_density == 0


def test_surroundings_protect_full_network_paths_and_other_assets():
    import math

    from scenariominer.pipeline_core.carla_visuals import surroundings_plan

    class FlatRoad(Road):
        def generate_waypoints(self, step):
            samples = super().generate_waypoints(step) + [waypoint(50, y, True) for y in range(-80, 81)]
            for wp in samples:
                wp.transform.location.z = 0
            return samples

    road = FlatRoad()
    paths = {"entities": {name: dict(x=[0, 40, 80], y=[0, 0, 0]) for name in ("Ego", "Actor")}}
    existing = [dict(x=0, y=60, radius=4)]
    result = surroundings_plan(road, paths, existing)
    assert result == surroundings_plan(road, paths, existing)
    assert result["placements"] and result["skipped_reason"] is None
    # V7 populates both sides of the corridor with diverse urban buildings and foliage.
    mesh_paths = {p["mesh_path"] for p in result["placements"]}
    assert len(mesh_paths) >= 5
    assert any(p["y"] > 0 for p in result["placements"])
    assert any(p["y"] < 0 for p in result["placements"])
    substrate = result["substrate"]
    assert substrate["z"] + substrate["scale"] / 2 < -0.1
    assert result["lawn"]["z"] < -0.1
    occupied = list(existing)
    for p in result["placements"]:
        assert all(math.hypot(p["x"] - w.transform.location.x, p["y"] - w.transform.location.y)
                   > p["radius"] + w.lane_width / 2 + 16 for w in road.generate_waypoints(1))
        assert all(math.hypot(p["x"] - x, p["y"]) > max(26, p["radius"] + 10) for x in (0, 40, 80))
        assert all(math.hypot(p["x"] - q["x"], p["y"] - q["y"])
                   > p["radius"] + q["radius"] + 2 for q in occupied)
        assert abs(p["x"] - substrate["x"]) + p["radius"] < substrate["scale"] / 2
        assert abs(p["y"] - substrate["y"]) + p["radius"] < substrate["scale"] / 2
        occupied.append(p)
    # Missing paths, elevation uncertainty and excessive extents reject the
    # complete background, including the substrate rather than only buildings.
    assert "substrate" not in surroundings_plan(road, {})
    paths["entities"]["Actor"]["x"][-1] = 1000
    assert surroundings_plan(road, paths)["skipped_reason"] == "region_too_large"

    class SlopedRoad(FlatRoad):
        def generate_waypoints(self, step):
            samples = super().generate_waypoints(step)
            samples[-1].transform.location.z = 0.11
            return samples
    assert surroundings_plan(SlopedRoad(), paths)["skipped_reason"] == "nonflat_scene"


def waypoint(x=0, y=0, junction=False):
    return SimpleNamespace(road_id=1, lane_id=-1, s=x, lane_width=4, is_junction=junction,
              transform=SimpleNamespace(location=SimpleNamespace(x=x, y=y), rotation=SimpleNamespace(yaw=0),
                           get_right_vector=lambda: SimpleNamespace(x=0, y=1)))


class Road:
    def generate_waypoints(self, step):
        return [waypoint(x) for x in range(101)]

    def get_waypoint_xodr(self, road, lane, s):
        return waypoint(s)


def config():
    return dict(version=1, source_sha256=hashlib.sha256(b"road").hexdigest(), context_reviewed=True,
                assets=[dict(blueprint="static.prop.test", radius=2)],
                exclusions=[dict(x=0, y=20, radius=5)],
                strips=[dict(asset=0, road_id=1, lane_id=-1, s_start=0, s_end=100,
                             offset=20, ground_z=0, yaw_offset=90)])


def test_repeatability_and_exclusions():
    c = config()
    result = plan(c, b"road", Road())
    assert result == plan(c, b"road", Road())
    assert result["rejected"] == 1
    assert len(result["placements"]) == 5
    c["strips"][0]["offset"] = 4
    assert not plan(c, b"road", Road())["placements"]


def test_cross_road_and_junction_exclusion():
    class Crossing(Road):
        def generate_waypoints(self, step):
            return super().generate_waypoints(step) + [waypoint(x, 20, True) for x in range(101)]
    assert not plan(config(), b"road", Crossing())["placements"]


def test_source_and_context_required():
    with pytest.raises(ValueError):
        plan(config(), b"changed", Road())
    c = config()
    c["context_reviewed"] = False
    with pytest.raises(ValueError):
        plan(c, b"road", Road())


def test_cooked_mesh_path_and_base_survive_plan():
    c = config()
    c["assets"][0].update(blueprint="static.prop.mesh",
                          mesh_path="/Game/Carla/Static/Building/SM_House01.SM_House01", base_z=0.5)
    item = plan(c, b"road", Road())["placements"][0]
    assert item["mesh_path"] == c["assets"][0]["mesh_path"]
    assert item["z"] == -0.5
    for path in ("", "/Game/Carla/Maps/Town05.Town05", "/Game/Carla/Static/../Maps/Town05.Town05",
                 "/Game/Carla/Static/Terrain/Town05.Town05",
                 "/Game/Carla/Static/Building/SM_House01.Other"):
        c["assets"][0]["mesh_path"] = path
        with pytest.raises(ValueError, match="object path"):
            plan(c, b"road", Road())


@pytest.mark.parametrize("extent,accepted", [(1, True), (0, False), (10, False)])
def test_cooked_mesh_runtime_bounds_and_cleanup(tmp_path, extent, accepted):
    from unittest.mock import Mock

    road = tmp_path / "road.xodr"
    road.write_bytes(b"road")
    c = config()
    c["max_assets"] = 1
    c["assets"][0].update(blueprint="static.prop.mesh",
                          mesh_path="/Game/Carla/Static/Building/SM_House01.SM_House01")
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(c))
    blueprint = Mock()
    actor = Mock(bounding_box=SimpleNamespace(location=SimpleNamespace(x=0, y=0),
                     extent=SimpleNamespace(x=extent, y=extent, z=extent)))
    actor.destroy.return_value = True
    model = Road()
    model.to_opendrive = lambda: "unchanged"
    world = SimpleNamespace(get_map=lambda: model,
                            get_blueprint_library=lambda: SimpleNamespace(find=lambda name: blueprint),
                            spawn_actor=lambda *args: actor)
    carla = SimpleNamespace(Transform=lambda *args: args, Location=lambda **kw: kw, Rotation=lambda **kw: kw)
    layer = VisualLayer(tmp_path)
    if extent == 0:
        with pytest.raises(ValueError, match="missing or empty"):
            layer.apply(carla, world, road, config_path)
    else:
        layer.apply(carla, world, road, config_path)
        assert len(layer.actors) == int(accepted)
        layer.close()
    blueprint.set_attribute.assert_any_call("mesh_path", c["assets"][0]["mesh_path"])
    blueprint.set_attribute.assert_any_call("scale", "1.0")
    actor.set_simulate_physics.assert_called_once_with(False)
    actor.set_collisions.assert_called_once_with(False)
    actor.destroy.assert_called_once()


def test_owned_cleanup_attempts_every_actor(tmp_path):
    called = []
    layer = VisualLayer(tmp_path)
    layer.actors = [SimpleNamespace(destroy=lambda: called.append(1) or False),
                    SimpleNamespace(destroy=lambda: called.append(2) or True)]
    with pytest.raises(RuntimeError):
        layer.close()
    assert called == [1, 2]
    assert (tmp_path / "recovery_required").exists()


def test_markings_cover_samples_far_from_topology_endpoints():
    from unittest.mock import Mock

    from scenariominer.pipeline_core.carla_review import _draw_opendrive_lane_markings

    start, end = waypoint(1000), waypoint(1002)
    for wp in (start, end):
        wp.left_lane_marking = SimpleNamespace(type="Solid", color="White", width=0.12)
        wp.right_lane_marking = None
        wp.section_id = 0
        wp.lane_type = "driving"
        wp.get_left_lane = lambda: None
        wp.get_right_lane = lambda: None
        wp.transform.location.z = 0
        wp.transform.location.distance = lambda other: 2
        wp.transform.get_right_vector = lambda: SimpleNamespace(x=0, y=1)
    start.next = lambda step: [end]
    end.next = lambda step: []
    road = SimpleNamespace(generate_waypoints=lambda step: [start, end])
    world = SimpleNamespace(get_map=lambda: road, debug=Mock())
    carla = SimpleNamespace(Color=lambda *args: args, LaneType=SimpleNamespace(Driving="driving"),
                            Location=lambda **kw: SimpleNamespace(**kw))
    _draw_opendrive_lane_markings(carla, world)
    assert world.debug.draw_line.called
    assert world.debug.draw_line.call_args.args[0].x == 1000
    # Connecting roads may span the entire reviewed trajectory. Declared
    # boundaries remain visible there; missing metadata never invents a line.
    world.debug.reset_mock()
    start.is_junction = end.is_junction = True
    _draw_opendrive_lane_markings(carla, world)
    assert world.debug.draw_line.called
    world.debug.reset_mock()
    start.left_lane_marking = None
    _draw_opendrive_lane_markings(carla, world)
    assert not world.debug.draw_line.called


def test_apron_requires_ground_and_keeps_sampling_after_rejection(tmp_path):
    from unittest.mock import Mock

    road = tmp_path / "road.xodr"
    road.write_bytes(b"road")
    trajectory = tmp_path / "trajectory.json"
    trajectory.write_text(json.dumps({"entities": {
        name: {"x": [100, 140], "y": [0, 0]} for name in ("Ego", "Actor")}}))
    waypoints = [waypoint(x) for x in (36, 54, 72, 90, 108, 126)]
    for wp in waypoints:
        wp.get_right_lane = lambda: None
        wp.transform.location.z = 0
        wp.transform.get_right_vector = lambda: SimpleNamespace(x=0, y=1)
    world = SimpleNamespace(get_map=lambda: SimpleNamespace(generate_waypoints=lambda step: waypoints),
                            get_spectator=lambda: Mock(),
                            get_settings=lambda: SimpleNamespace(synchronous_mode=True),
                            ground_projection=lambda loc, distance: None)
    carla = SimpleNamespace(Location=lambda **kw: SimpleNamespace(**kw), Transform=lambda loc: loc)
    assert not apron_config(carla, world, road, trajectory)["strips"]
    world.ground_projection = lambda loc, distance: (
        None if 70 < loc.x < 74 else SimpleNamespace(location=SimpleNamespace(z=0)))
    result = apron_config(carla, world, road, trajectory)
    assert any(s["s_start"] > 72 for s in result["strips"])
    assert len({s["offset"] for s in result["strips"]}) >= 5


def test_empty_planner_queue_guard_preserves_nonempty_extension():
    from scenariominer.pipeline_core.carla_review import _SR_OPENDRIVE_WRAPPER

    calls = []

    class Planner:
        def _compute_next_waypoints(self, k=1):
            calls.append(k)
            return self._waypoints_queue[-1]

    snippet = _SR_OPENDRIVE_WRAPPER.split("_extend = _LP._compute_next_waypoints")[1].split(
        "_bt = grp.GlobalRoutePlanner")[0]
    exec("_extend = _LP._compute_next_waypoints" + snippet, {"_LP": Planner})
    planner = Planner()
    planner._waypoints_queue = []
    assert planner._compute_next_waypoints(100) is None
    assert not calls
    planner._waypoints_queue = ["last"]
    assert planner._compute_next_waypoints(3) == "last"
    assert calls == [3]

