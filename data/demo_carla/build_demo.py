"""Convert three approved ScenarioMiner exports and record them in CARLA 0.9.16."""

import argparse
from copy import deepcopy
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import carla
import imageio_ffmpeg
import xmlschema


HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
MEDIA = REPO / "apps/web/public/carla-demo"
TOWN = "Town05_Opt"
SOURCES = {
    "cut_in": ("TC04", "SCN-7639-014"),
    "hard_braking": ("TC03", "SCN-7639-013"),
    "pedestrian_crossing": ("TC01", "SCN-7639-001"),
}
FPS = 25
WIDTH, HEIGHT = 960, 540
ENVIRONMENT = """<GlobalAction><EnvironmentAction>
    <Environment name="Town05Day">
      <TimeOfDay animation="false" dateTime="2020-03-20T12:00:00"/>
      <Weather cloudState="cloudy">
        <Sun intensity="0.65" azimuth="4.54" elevation="1.0"/>
        <Fog visualRange="100000"/>
        <Precipitation precipitationType="dry" intensity="0"/>
      </Weather>
      <RoadCondition frictionScaleFactor="1.0"/>
    </Environment>
  </EnvironmentAction></GlobalAction>"""


def actions(root, role):
    return root.find(f"./Storyboard/Init/Actions/Private[@entityRef='{role}']")


def set_lane(root, role, lane_id, s):
    actions(root, role).find(".//LanePosition").attrib.update(
        roadId="34", laneId=str(lane_id), s=str(s),
    )


def move_crossing_to_town(root, road):
    # Original x is distance along the standalone road, y is left of the road axis.
    # On road 34, lane 4 is the outside lane and s decreases in the driving direction.
    set_lane(root, "Ego", 4, 123.278)
    trajectory = root.find(".//FollowTrajectoryAction/Trajectory")
    positions = [actions(root, "Actor").find(".//WorldPosition")]
    positions += trajectory.findall(".//WorldPosition")
    for position in positions:
        s = 123.278 - (float(position.get("x")) - 100)
        lane = road.get_waypoint_xodr(34, 4, s)
        right = lane.transform.get_right_vector()
        offset = -float(position.get("y")) - 1.75
        origin = lane.transform.location
        heading = -math.radians(lane.transform.rotation.yaw - 90)
        position.attrib.update(
            x=f"{origin.x + right.x * offset:.4f}",
            y=f"{-origin.y - right.y * offset:.4f}",
            z=f"{origin.z + 0.08:.4f}",
            h=f"{heading:.6f}",
        )


def convert(case, kind, code, road, schema):
    source = REPO / "submission/evaluation" / case / f"{code}_da-duyet.zip"
    with ZipFile(source) as archive:
        root = ET.fromstring(archive.read(f"{code}.xosc"))
        xodr = archive.read("straight_road.xodr")
    root.find("FileHeader").set("revMinor", "0")
    if root.find("ParameterDeclarations") is None:
        root.insert(1, ET.Element("ParameterDeclarations"))

    for obj in root.findall("./Entities/ScenarioObject"):
        is_ego = obj.get("name") == "Ego"
        actor = obj.find("Vehicle")
        if actor is not None:
            actor.set("name", "vehicle.tesla.model3")
        else:
            actor = obj.find("Pedestrian")
            actor.set("model", "walker.pedestrian.0001")
        props = actor.find("Properties")
        if props is None:
            props = ET.SubElement(actor, "Properties")
        if is_ego:
            ET.SubElement(props, "Property", name="type", value="ego_vehicle")
        if actor.tag == "Vehicle":
            ET.SubElement(props, "Property", name="color", value="20,90,220" if is_ego else "225,45,20")
    for event in root.iter("Event"):
        if event.get("priority") == "override":
            event.set("priority", "overwrite")

    if kind == "cut_in":
        lane_change = root.find(".//LaneChangeAction")
        dynamics = lane_change.find("LaneChangeActionDynamics")
        speed = float(actions(root, "Actor").find(".//AbsoluteTargetSpeed").get("value"))
        distance = speed * float(dynamics.get("value"))
        dynamics.attrib.update(dynamicsShape="linear", dynamicsDimension="distance", value=f"{distance:.3f}")
        target = lane_change.find("LaneChangeTarget")
        target.remove(target.find("AbsoluteTargetLane"))
        ET.SubElement(target, "RelativeTargetLane", entityRef="Actor", value="1")
    elif kind == "hard_braking":
        brake = root.find(".//Event[@name='brake']")
        dynamics = brake.find(".//SpeedActionDynamics")
        before = float(root.find(".//Event[@name='pre']//AbsoluteTargetSpeed").get("value"))
        after = float(brake.find(".//AbsoluteTargetSpeed").get("value"))
        duration = (before - after) / float(dynamics.get("value"))
        dynamics.attrib.update(dynamicsDimension="time", value=f"{duration:.3f}")
    else:
        follow = root.find(".//FollowTrajectoryAction")
        reference = follow.find("TrajectoryRef")
        trajectory = reference.find("Trajectory")
        follow.remove(reference)
        follow.insert(0, trajectory)
        vertices = trajectory.findall("./Shape/Polyline/Vertex")
        for vertex in vertices:
            vertex.set("time", "0")
        # The pedestrian controller divides by planar distance to its next point.
        # Keep its first waypoint clear of the initial spawn position.
        first, last = (vertex.find("./Position/WorldPosition") for vertex in vertices)
        dx, dy = (float(last.get(axis)) - float(first.get(axis)) for axis in ("x", "y"))
        distance = math.hypot(dx, dy)
        first.set("x", str(float(first.get("x")) + dx / distance))
        first.set("y", str(float(first.get("y")) + dy / distance))
        stop = root.find("./Storyboard/StopTrigger")
        for act in root.findall("./Storyboard/Story/Act"):
            act.remove(act.find("StopTrigger"))
            act.append(deepcopy(stop))

    root.find("./Storyboard/Init/Actions").insert(0, ET.fromstring(ENVIRONMENT))
    folder = HERE / kind
    folder.mkdir(exist_ok=True)
    (folder / "straight_road.xodr").write_bytes(xodr)

    def export(filename):
        ET.indent(root, space="  ")
        path = folder / filename
        ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
        schema.validate(str(path))
        return path

    export("standalone.xosc")
    root.find("./RoadNetwork/LogicFile").set("filepath", TOWN)
    if kind == "cut_in":
        set_lane(root, "Ego", 3, 123.278)
        set_lane(root, "Actor", 4, 104.0)
    elif kind == "hard_braking":
        set_lane(root, "Ego", 3, 123.278)
        set_lane(root, "Actor", 3, 98.278)
    else:
        move_crossing_to_town(root, road)
    return export("town05.xosc")


def spawn_camera(world, ego):
    blueprint = world.get_blueprint_library().find("sensor.camera.rgb")
    settings = {
        "image_size_x": str(WIDTH), "image_size_y": str(HEIGHT), "fov": "89",
        "sensor_tick": str(1 / FPS), "motion_blur_intensity": "0",
        "lens_flare_intensity": "0", "bloom_intensity": "0",
    }
    for name, value in settings.items():
        if blueprint.has_attribute(name):
            blueprint.set_attribute(name, value)
    position = carla.Transform(carla.Location(x=-9.0, z=4.5), carla.Rotation(pitch=-17))
    return world.spawn_actor(blueprint, position, attach_to=ego,
                             attachment_type=carla.AttachmentType.Rigid)


def write_video(frames, output):
    if len(frames) < FPS:
        raise RuntimeError(f"CARLA camera only produced {len(frames)} frames")
    frames.sort(key=lambda item: item[0])
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(prefix="p055-camera-") as directory:
        raw = Path(directory) / "frames.bgra"
        # Resample on simulator time instead of assuming the camera runs at a fixed FPS.
        start, end = frames[0][0], frames[-1][0]
        index = 0
        with raw.open("wb") as stream:
            for tick in range(1 + int((end - start) * FPS)):
                t = start + tick / FPS
                while index + 1 < len(frames) and frames[index + 1][0] <= t:
                    index += 1
                stream.write(frames[index][1])
        args = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pixel_format", "bgra",
                "-video_size", f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS), "-i", str(raw), "-an",
                "-c:v", "libx264", "-crf", "24", "-preset", "fast", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", str(output)]
        subprocess.run(args, check=True)


def verify_event(kind, traces, road):
    if len(traces) < 2:
        raise RuntimeError("No actor motion recorded")
    if kind == "cut_in":
        lanes = []
        for _, _, _, location, ego_location in traces:
            actor = road.get_waypoint(location)
            ego = road.get_waypoint(ego_location)
            if not lanes or lanes[-1] != actor.lane_id:
                lanes.append(actor.lane_id)
            if lanes[:2] == [4, 3] and actor.road_id == ego.road_id and actor.s < ego.s:
                return f"lane 4 -> 3, {ego.s - actor.s:.1f} m ahead of Ego"
    elif kind == "hard_braking":
        speeds = [speed for _, speed, _, _, _ in traces]
        drop = max(speeds[:max(1, len(speeds) // 2)]) - min(speeds[len(speeds) // 2:])
        if drop >= 3:
            return f"lead vehicle slowed by {drop:.1f} m/s"
    else:
        crossed = []
        for _, _, _, location, ego_location in traces:
            walker = road.get_waypoint(location, project_to_road=False)
            ego = road.get_waypoint(ego_location)
            if walker and walker.road_id == ego.road_id and walker.lane_id == ego.lane_id:
                crossed.append(location)
        if crossed and traces[0][3].distance(crossed[-1]) >= 1:
            return f"pedestrian walked {traces[0][3].distance(crossed[-1]):.1f} m and entered Ego's lane"
    raise RuntimeError(f"Recorded motion did not confirm {kind}")


def record(client, scenario, kind, runner, carla_root):
    world = client.get_world()
    road = world.get_map()
    env = dict(os.environ, PYTHONPATH=str(carla_root / "PythonAPI/carla"),
               SCENARIO_RUNNER_ROOT=str(runner))
    cmd = [sys.executable, "-u", str(runner / "scenario_runner.py"),
           "--openscenario", str(scenario), "--timeout", "35"]
    frames, traces = [], []
    camera = None
    lock = threading.Lock()

    def save(image):
        # CARLA exposes a view tied to the image callback's lifetime.
        pixels = bytes(image.raw_data)
        with lock:
            frames.append((image.timestamp, pixels))

    with subprocess.Popen(cmd, cwd=runner, env=env) as run:
        deadline = time.monotonic() + 55
        last_frame = None
        vehicle_id = actor_id = None
        try:
            while run.poll() is None:
                if time.monotonic() > deadline:
                    raise TimeoutError("ScenarioRunner did not finish")
                if vehicle_id is None:
                    actors = {actor.attributes.get("role_name"): actor for actor in world.get_actors()}
                    if "Ego" not in actors or "Actor" not in actors:
                        time.sleep(0.03)
                        continue
                    vehicle_id, actor_id = actors["Ego"].id, actors["Actor"].id
                    camera = spawn_camera(world, actors["Ego"])
                    camera.listen(save)
                snapshot = world.get_snapshot()
                ego, other = snapshot.find(vehicle_id), snapshot.find(actor_id)
                if snapshot.frame != last_frame and ego is not None and other is not None:
                    last_frame = snapshot.frame
                    velocity = other.get_velocity()
                    traces.append((snapshot.timestamp.elapsed_seconds, math.hypot(velocity.x, velocity.y),
                                   snapshot.frame, other.get_transform().location,
                                   ego.get_transform().location))
                time.sleep(0.018)
        finally:
            if camera is not None and camera.is_alive:
                camera.stop()
                camera.destroy()
            if run.poll() is None:
                run.terminate()
        if run.wait() != 0:
            raise RuntimeError(f"ScenarioRunner failed for {kind}")

    result = verify_event(kind, traces, road)
    with lock:
        write_video(frames, MEDIA / f"{kind}.mp4")
    print(f"{kind}: {result}; {len(frames)} camera frames", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--carla-root", type=Path, required=True)
    parser.add_argument("--only", choices=SOURCES)
    args = parser.parse_args()
    runner = args.runner.resolve()
    schema = xmlschema.XMLSchema(str(runner / "srunner/openscenario/OpenSCENARIO.xsd"))
    client = carla.Client("127.0.0.1", 2000)
    client.set_timeout(60)
    world = client.get_world()
    if world.get_map().name.rsplit("/", 1)[-1] != TOWN:
        world = client.load_world(TOWN)
    road = world.get_map()
    MEDIA.mkdir(parents=True, exist_ok=True)

    for kind, (case, code) in SOURCES.items():
        if args.only and args.only != kind:
            continue
        scenario = convert(case, kind, code, road, schema)
        record(client, scenario, kind, runner, args.carla_root.resolve())
        with ZipFile(MEDIA / f"{kind}.zip", "w", ZIP_DEFLATED) as bundle:
            for name in ("town05.xosc", "standalone.xosc", "straight_road.xodr"):
                bundle.write(scenario.parent / name, arcname=name)


if __name__ == "__main__":
    main()
