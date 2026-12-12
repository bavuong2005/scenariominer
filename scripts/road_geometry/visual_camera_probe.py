"""Compare source-road environment at a recorded chase pose, without scenario actors."""

import csv
import hashlib
import importlib.util
import json
import math
import os
import queue
import sys
from pathlib import Path

import carla
from scenariominer.carla_endpoint import admission_endpoint
from scenariominer.pipeline_core.carla_visuals import VisualLayer, apron_config, daylight_weather


def main():
    job, output = map(Path, sys.argv[1:3])
    output.mkdir(parents=True, exist_ok=True)
    placement = json.loads((job / "visual_placement.json").read_text())
    catalog = json.loads(Path(sys.argv[3]).read_text())["assets"] if len(sys.argv) > 3 else None
    if len(sys.argv) > 4:
        spec = importlib.util.spec_from_file_location("candidate_visuals", sys.argv[4])
        candidate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(candidate)
        layer_type, config_builder = candidate.VisualLayer, candidate.apron_config
    else:
        layer_type, config_builder = VisualLayer, apron_config
    with admission_endpoint("visual-camera-probe", output, wait_seconds=5):
        client = carla.Client(os.environ["CARLA_HOST"], int(os.getenv("CARLA_PORT", "2000")))
        client.set_timeout(15)
        world = client.get_world()
        if os.getenv("VISUAL_PROBE_LOAD_SOURCE") == "true":
            client.set_timeout(120)
            road = next((job / "inputs").glob("*.xodr"))
            source = road.read_text()
            source = source[source.index("<OpenDRIVE"):]
            world = client.generate_opendrive_world(source, carla.OpendriveGenerationParameters(
                vertex_distance=2, max_road_length=50, wall_height=0, additional_width=10,
                smooth_junctions=True, enable_mesh_visibility=True))
            client.set_timeout(15)
        if hashlib.sha256(world.get_map().to_opendrive().encode()).hexdigest() != placement["runtime_opendrive_sha256"]:
            raise RuntimeError("Current map differs from recorded job")
        with (job / "control_log.csv").open() as stream:
            pose = next(row for row in csv.DictReader(stream) if row["role"] == "Ego")
        yaw = float(pose["yaw_deg"])
        transform = carla.Transform(carla.Location(
            x=float(pose["x"]) - 9 * math.cos(math.radians(yaw)),
            y=float(pose["y"]) - 9 * math.sin(math.radians(yaw)), z=4.5),
            carla.Rotation(yaw=yaw, pitch=-17))
        original_settings, original_weather = world.get_settings(), world.get_weather()
        spectator = world.get_spectator()
        spectator_pose = spectator.get_transform()
        layer = layer_type(output)
        camera = None
        try:
            settings = world.get_settings()
            settings.synchronous_mode = True
            settings.fixed_delta_seconds = 0.05
            world.apply_settings(settings)
            spectator.set_transform(transform)

            def capture(name, exposure):
                nonlocal camera
                bp = world.get_blueprint_library().find("sensor.camera.rgb")
                for key, value in dict(image_size_x="960", image_size_y="540", fov="89",
                                       exposure_mode="histogram", exposure_compensation="-0.1",
                                       exposure_min_bright=exposure, exposure_max_bright=exposure,
                                       gamma="2.2", motion_blur_intensity="0", bloom_intensity="0").items():
                    bp.set_attribute(key, value)
                camera = world.spawn_actor(bp, transform)
                samples = queue.Queue()
                camera.listen(samples.put)
                for _ in range(35):
                    world.tick()
                    sample = samples.get(timeout=15)
                sample.save_to_disk(str(output / name))
                camera.stop()
                if camera.destroy() is False:
                    raise RuntimeError("Camera cleanup unconfirmed")
                camera = None

            capture("before.png", "9.5")
            world.set_weather(daylight_weather(world.get_weather()))
            road = next((job / "inputs").glob("*.xodr"))
            config = config_builder(carla, world, road, job / "inputs/trajectory.json", catalog=catalog)
            config_path = output / "config.json"
            config_path.write_text(json.dumps(config))
            layer.apply(carla, world, road, config_path)
            if os.getenv("VISUAL_PROBE_MARKINGS"):
                spec = importlib.util.spec_from_file_location(
                    "scenariominer.pipeline_core.candidate_review", os.environ["VISUAL_PROBE_MARKINGS"])
                renderer = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(renderer)
                renderer._draw_opendrive_lane_markings(carla, world)
            capture("after.png", "10.5")
            (output / "evidence.json").write_text(json.dumps(dict(
                camera=dict(x=transform.location.x, y=transform.location.y, z=4.5, yaw=yaw, pitch=-17),
                actors_simulated=False, source_job=job.name,
                runtime_opendrive_unchanged=hashlib.sha256(world.get_map().to_opendrive().encode()).hexdigest()
                == placement["runtime_opendrive_sha256"]), indent=2))
        finally:
            try:
                if camera is not None:
                    camera.stop()
                    if camera.destroy() is False:
                        (output / "recovery_required").touch()
            finally:
                try:
                    layer.close()
                finally:
                    spectator.set_transform(spectator_pose)
                    world.set_weather(original_weather)
                    world.apply_settings(original_settings)


if __name__ == "__main__":
    main()
