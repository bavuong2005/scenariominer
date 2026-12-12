"""Controlled flat-fixture visual probe; never a validation of AV2 roadside context.

Run inside carla-worker: python visual_probe.py ROAD OUTPUT
Uses the shared endpoint lock and refuses a busy/recovery endpoint.
"""

import hashlib
import json
import os
import queue
import sys
import time
from pathlib import Path

import carla
from scenariominer.carla_endpoint import admission_endpoint
from scenariominer.pipeline_core.carla_visuals import VisualLayer


def main():
    road, output = Path(sys.argv[1]), Path(sys.argv[2])
    output.mkdir(parents=True, exist_ok=True)
    with admission_endpoint("visual-probe", output, wait_seconds=5):
        client = carla.Client(os.environ["CARLA_HOST"], int(os.getenv("CARLA_PORT", "2000")))
        client.set_timeout(120)
        previous = client.get_world().get_map().name
        started = time.perf_counter()
        world = client.generate_opendrive_world(road.read_text(), carla.OpendriveGenerationParameters(
            vertex_distance=2, max_road_length=50, wall_height=0, additional_width=10,
            smooth_junctions=True, enable_mesh_visibility=True))
        load_seconds = time.perf_counter() - started
        settings = world.get_settings()
        sync = world.get_settings()
        sync.synchronous_mode = True
        sync.fixed_delta_seconds = 0.05
        world.apply_settings(sync)
        layer = VisualLayer(output)
        camera = None
        try:
            world.set_weather(carla.WeatherParameters.CloudyNoon)
            bp = world.get_blueprint_library().find("sensor.camera.rgb")
            bp.set_attribute("image_size_x", "1280")
            bp.set_attribute("image_size_y", "720")
            camera = world.spawn_actor(bp, carla.Transform(carla.Location(x=65, y=-2, z=8),
                                                         carla.Rotation(pitch=-15, yaw=0)))
            samples = queue.Queue()
            camera.listen(samples.put)

            def capture(name):
                begin = time.perf_counter()
                for _ in range(40):
                    world.tick()
                    sample = samples.get(timeout=15)
                sample.save_to_disk(str(output / name))
                return 40 / (time.perf_counter() - begin)

            baseline = capture("before.png")
            # Only this supplied flat fixture is reviewed: no scenario actors run.
            config = dict(version=1, source_sha256=hashlib.sha256(road.read_bytes()).hexdigest(),
                          context_reviewed=True, max_assets=20, spacing=15, clearance=5,
                          assets=[dict(blueprint="static.prop.gardenlamp", radius=1)],
                          exclusions=[dict(x=0, y=0, radius=20)],
                          strips=[dict(asset=0, road_id=0, lane_id=-1, s_start=80, s_end=220,
                                       offset=14, ground_z=0, yaw_offset=0)])
            config_path = output / "config.json"
            config_path.write_text(json.dumps(config))
            start = time.perf_counter()
            layer.apply(carla, world, road, config_path)
            placement_seconds = time.perf_counter() - start
            enhanced = capture("after.png")
            (output / "probe.json").write_text(json.dumps(dict(
                carla=client.get_server_version(), previous_map=previous,
                load_seconds=load_seconds, placement_seconds=placement_seconds,
                baseline_capture_fps=baseline, enhanced_capture_fps=enhanced,
                actors_simulated=False, memory_measured=False), indent=2))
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
                    world.apply_settings(settings)
                    client.load_world(previous.rsplit("/", 1)[-1])


if __name__ == "__main__":
    main()

