"""Measure installed cooked meshes without loading a reference town or changing roads.

Run in carla-worker: python mesh_catalog_probe.py output_dir /Game/.../Mesh.Mesh ...
"""

import hashlib
import json
import math
import os
import sys
from pathlib import Path

import carla
from scenariominer.carla_endpoint import admission_endpoint


def main():
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=True)
    with admission_endpoint("mesh-catalog-probe", output, wait_seconds=5):
        client = carla.Client(os.environ["CARLA_HOST"], int(os.getenv("CARLA_PORT", "2000")))
        client.set_timeout(20)
        world = client.get_world()
        before = world.get_map().to_opendrive()
        measured = []
        for path in sys.argv[2:]:
            actor = None
            try:
                bp = world.get_blueprint_library().find("static.prop.mesh")
                bp.set_attribute("mesh_path", path)
                # Isolated above the world, no simulation ticks or actor motion.
                actor = world.spawn_actor(bp, carla.Transform(carla.Location(z=1000)))
                actor.set_simulate_physics(False)
                actor.set_collisions(False)
                box = actor.bounding_box
                radius = math.hypot(box.location.x, box.location.y) + math.hypot(box.extent.x, box.extent.y)
                if radius <= 0.01 or box.extent.z <= 0.01:
                    raise RuntimeError(f"Missing or empty mesh: {path}")
                measured.append(dict(blueprint="static.prop.mesh", mesh_path=path,
                                     radius=math.ceil(radius * 100) / 100,
                                     base_z=box.location.z - box.extent.z,
                                     extent=dict(x=box.extent.x, y=box.extent.y, z=box.extent.z),
                                     pivot=dict(x=box.location.x, y=box.location.y, z=box.location.z)))
            finally:
                if actor is not None and actor.destroy() is False:
                    (output / "recovery_required").touch()
                    raise RuntimeError("Mesh probe cleanup unconfirmed")
        if world.get_map().to_opendrive() != before:
            raise RuntimeError("Road network changed")
        (output / "catalog.json").write_text(json.dumps(dict(
            server_version=client.get_server_version(), assets=measured,
            runtime_opendrive_sha256=hashlib.sha256(before.encode()).hexdigest(),
            runtime_opendrive_unchanged=True, actors_simulated=False), indent=2))
        print(json.dumps(measured, indent=2))


if __name__ == "__main__":
    main()
