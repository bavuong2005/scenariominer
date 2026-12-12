"""Experimental flat-scene surroundings. Does not modify roads or run actors."""

import csv
import hashlib
import json
import math
import os
import queue
import sys
from pathlib import Path

import carla
from scenariominer.carla_endpoint import admission_endpoint
from scenariominer.pipeline_core.carla_visuals import daylight_weather


def main():
    job, output = map(Path, sys.argv[1:3])
    output.mkdir(parents=True, exist_ok=True)
    with admission_endpoint("scenery-blocks-probe", output, wait_seconds=5):
        client = carla.Client(os.environ["CARLA_HOST"], int(os.getenv("CARLA_PORT", "2000")))
        client.set_timeout(120)
        road = next((job / "inputs").glob("*.xodr"))
        source = road.read_text()
        world = client.generate_opendrive_world(source[source.index("<OpenDRIVE"):],
            carla.OpendriveGenerationParameters(vertex_distance=2, max_road_length=50,
                wall_height=0, additional_width=10, smooth_junctions=True, enable_mesh_visibility=True))
        before = world.get_map().to_opendrive()
        settings, weather = world.get_settings(), world.get_weather()
        spectator = world.get_spectator()
        original_pose = spectator.get_transform()
        owned, camera, records = [], None, []
        try:
            samples = world.get_map().generate_waypoints(1)
            zs = [w.transform.location.z for w in samples]
            if max(zs) - min(zs) > 0.1:
                raise ValueError("Flat-scene probe refuses non-flat terrain")
            z = sum(zs) / len(zs)
            data = json.loads((job / "inputs/trajectory.json").read_text())
            corridor = [(x, -y) for e in data["entities"].values() for x, y in zip(e["x"], e["y"])]
            with (job / "control_log.csv").open() as stream:
                ego = next(r for r in csv.DictReader(stream) if r["role"] == "Ego")
            ex, ey, yaw = float(ego["x"]), float(ego["y"]), float(ego["yaw_deg"])
            pose = carla.Transform(carla.Location(x=ex-9*math.cos(math.radians(yaw)),
                y=ey-9*math.sin(math.radians(yaw)), z=z+4.5), carla.Rotation(yaw=yaw, pitch=-17))
            spectator.set_transform(pose)
            sync = world.get_settings()
            sync.synchronous_mode, sync.fixed_delta_seconds = True, 0.05
            world.apply_settings(sync)
            world.set_weather(daylight_weather(world.get_weather()))

            def spawn(path, x, y, height, angle=0, scale=1, tint=None):
                object_names = set(world.get_names_of_all_objects()) if tint else set()
                bp = world.get_blueprint_library().find("static.prop.mesh")
                bp.set_attribute("mesh_path", path)
                bp.set_attribute("scale", str(scale))
                actor = world.spawn_actor(bp, carla.Transform(carla.Location(x=x,y=y,z=height),
                                                              carla.Rotation(yaw=angle)))
                owned.append(actor)
                actor.set_simulate_physics(False)
                actor.set_collisions(False)
                if actor.bounding_box.extent.z <= 0.001:
                    raise RuntimeError("Empty mesh: " + path)
                if tint:
                    names = set(world.get_names_of_all_objects()) - object_names
                    if len(names) != 1:
                        raise RuntimeError("Cannot uniquely identify owned ground material")
                    texture = carla.TextureColor(32,32)
                    for tx in range(32):
                        for ty in range(32):
                            noise = ((tx*17+ty*31) % 13)-6
                            texture.set(tx,ty,carla.Color(*(max(0,min(255,c+noise)) for c in tint),255))
                    world.apply_color_texture_to_object(next(iter(names)),carla.MaterialParameter.Diffuse,texture)
                records.append(dict(mesh=path,x=x,y=y,z=height,yaw=angle,scale=scale))
                return actor

            bp = world.get_blueprint_library().find("sensor.camera.rgb")
            for key,value in dict(image_size_x="960",image_size_y="540",fov="89",
                                  exposure_min_bright="10.5",exposure_max_bright="10.5",
                                  motion_blur_intensity="0").items():
                bp.set_attribute(key,value)
            camera = world.spawn_actor(bp, pose)
            images = queue.Queue()
            camera.listen(images.put)

            def capture(name):
                for _ in range(30):
                    world.tick()
                    frame = images.get(timeout=20)
                frame.save_to_disk(str(output/name))

            capture("before.png")
            cube = "/Game/Carla/Static/Ground/GroundCube.GroundCube"
            house = "/Game/Carla/Static/Building/SM_House01.SM_House01"
            tree = "/Game/Carla/Static/Vegetation/Trees/SM_Japanese_Maple_01.SM_Japanese_Maple_01"
            # Visual substrate below the original flat road; never collidable,
            # never replaces its surface. Its placement is only valid in this
            # explicitly illustrative, verified-flat experiment.
            spawn(cube,ex,ey,z-200.2,scale=400,tint=(60,85,38))
            # 20 m tiles; enclosing disc also protects corners against every
            # lane and full actor corridor. Road apron adds 10 m, kept clear.
            tiles = []
            for gx in range(math.floor((ex-100)/20),math.ceil((ex+100)/20)):
                for gy in range(math.floor((ey-100)/20),math.ceil((ey+100)/20)):
                    x,y = gx*20,gy*20
                    if min(math.hypot(x-px,y-py) for px,py in corridor) > 100:
                        continue
                    nearest = min(samples,key=lambda w:math.hypot(x-w.transform.location.x,y-w.transform.location.y))
                    if any(math.hypot(x-w.transform.location.x,y-w.transform.location.y)
                           < 14.15+w.lane_width/2+11 for w in samples):
                        continue
                    if any(math.hypot(x-px,y-py)<26 for px,py in corridor):
                        continue
                    tiles.append((x,y,nearest.transform.rotation.yaw))
            for index,(x,y,angle) in enumerate(tiles):
                spawn(house if index%3==0 else tree,x,y,z-0.05,angle)
            from scenariominer.pipeline_core.carla_review import _draw_opendrive_lane_markings
            _draw_opendrive_lane_markings(carla,world)
            capture("after.png")
            if before != world.get_map().to_opendrive():
                raise RuntimeError("Road changed")
            (output/"evidence.json").write_text(json.dumps(dict(assets=records,
                runtime_opendrive_unchanged=True, runtime_sha256=hashlib.sha256(before.encode()).hexdigest(),
                actors_simulated=False, terrain="illustrative flat scene only",
                camera=dict(x=pose.location.x,y=pose.location.y,z=pose.location.z,yaw=yaw,pitch=-17)),indent=2))
        finally:
            failed = False
            if camera is not None:
                try:
                    camera.stop()
                except RuntimeError:
                    failed = True
                owned.append(camera)
            for actor in owned:
                try:
                    failed |= actor.destroy() is False
                except RuntimeError:
                    failed = True
            try:
                spectator.set_transform(original_pose)
                world.set_weather(weather)
                world.apply_settings(settings)
            except RuntimeError:
                failed = True
            if failed:
                (output/"recovery_required").touch()
                raise RuntimeError("Probe cleanup unconfirmed")


if __name__ == "__main__":
    main()
