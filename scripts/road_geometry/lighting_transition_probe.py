"""Fixed-camera temporal lighting diagnosis; no scenario actors or motion."""
import csv
import json
import math
import os
import queue
from pathlib import Path

import carla
from scenariominer.carla_endpoint import admission_endpoint
from scenariominer.pipeline_core.carla_visuals import VisualLayer, daylight_weather

out = Path('/var/lib/scenariominer/artifacts/lighting-transition-probe')
out.mkdir(exist_ok=True)
job = Path('/var/lib/scenariominer/artifacts/scenarios/51b2efa3-0a88-4d24-b8aa-f9fe98d0f5fc/review/4160b7b6-3ab4-44e8-9937-244969745b7e')
with admission_endpoint('lighting-transition-probe', out, wait_seconds=5):
    client = carla.Client(os.environ['CARLA_HOST'], 2000)
    client.set_timeout(120)
    road = next((job/'inputs').glob('*.xodr'))
    source = road.read_text()
    world = client.generate_opendrive_world(source[source.index('<OpenDRIVE'):], carla.OpendriveGenerationParameters(vertex_distance=2,max_road_length=50,wall_height=0,additional_width=10,smooth_junctions=True,enable_mesh_visibility=True))
    settings, weather = world.get_settings(), world.get_weather()
    spectator = world.get_spectator()
    old_pose = spectator.get_transform()
    with (job/'control_log.csv').open() as stream:
        row = next(r for r in csv.DictReader(stream) if r['role']=='Ego')
    yaw = float(row['yaw_deg'])
    pose = carla.Transform(carla.Location(x=float(row['x'])-9*math.cos(math.radians(yaw)),y=float(row['y'])-9*math.sin(math.radians(yaw)),z=4.5),carla.Rotation(yaw=yaw,pitch=-17))
    layer, camera = VisualLayer(out), None
    evidence = dict(default_weather=str(weather), stages=[])
    try:
        spectator.set_transform(pose)
        sync = world.get_settings()
        sync.synchronous_mode, sync.fixed_delta_seconds = True, 0.04
        world.apply_settings(sync)
        layer.apply(carla,world,road,job/'visual_config.json')
        layer.apply_surroundings(carla,world,road,job/'inputs/trajectory.json')
        for label in ('default','daylight','warm'):
            if label=='daylight':
                world.set_weather(daylight_weather(world.get_weather()))
            if label=='warm':
                w=daylight_weather(world.get_weather())
                w.sun_altitude_angle=20
                w.sun_azimuth_angle=260
                world.set_weather(w)
            bp=world.get_blueprint_library().find('sensor.camera.rgb')
            for key,value in dict(image_size_x='960',image_size_y='540',fov='89',exposure_mode='histogram',exposure_min_bright='9.5',exposure_max_bright='9.5',exposure_compensation='-0.1',gamma='2.2',motion_blur_intensity='0',bloom_intensity='0').items():
                bp.set_attribute(key,value)
            camera=world.spawn_actor(bp,pose)
            samples=queue.Queue()
            camera.listen(samples.put)
            for frame in range(40):
                world.tick()
                sample=samples.get(timeout=15)
                if frame in (0,1,4,9,24,39):
                    sample.save_to_disk(str(out/f'{label}-{frame:02d}.png'))
                    evidence['stages'].append(dict(label=label,frame=frame,weather=str(world.get_weather())))
            camera.stop()
            if camera.destroy() is False:
                raise RuntimeError('camera cleanup failed')
            camera=None
        (out/'evidence.json').write_text(json.dumps(evidence,indent=2))
    finally:
        failed=False
        if camera is not None:
            try:
                camera.stop()
            except Exception:
                failed=True
            try:
                failed |= camera.destroy() is False
            except Exception:
                failed=True
        try:
            layer.close()
        finally:
            spectator.set_transform(old_pose)
            world.set_weather(weather)
            world.apply_settings(settings)
        if failed:
            (out/'recovery_required').touch()
            raise RuntimeError('camera cleanup unconfirmed')
