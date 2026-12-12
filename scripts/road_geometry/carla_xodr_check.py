"""Kiểm tra CARLA dựng được world từ `road.xodr` của hướng C (chạy trong container carla-worker, CARLA -nullrhi).

    python carla_xodr_check.py <method_dir> [case-prefix ...]

Mỗi ca: `generate_opendrive_world` từ `report/road_geometry/<method_dir>/<ca>/road.xodr`; đếm road/làn/đoạn topology;
lấy waypoint CARLA tại vị trí đầu của Ego/Actor trong log (trục y của CARLA ngược OpenDRIVE) và so road/làn với
`placement` mà esmini dùng; thả một xe ở đó, chạy 40 tick đồng bộ, xem xe có rơi khỏi mặt đường không (z).
"""
import json
import os
import sys
import time
from pathlib import Path

import carla

ROOT = Path(__file__).resolve().parents[2] / "report" / "road_geometry"
PARAMS = carla.OpendriveGenerationParameters(vertex_distance=2.0, max_road_length=50.0, wall_height=0.0,
                                             additional_width=0.6, smooth_junctions=True, enable_mesh_visibility=True)


def main():
    mdir, prefs = sys.argv[1], sys.argv[2:]
    client = carla.Client(os.getenv("CARLA_HOST", "host.docker.internal"), int(os.getenv("CARLA_PORT", "2000")))
    client.set_timeout(120.0)
    for d in sorted((ROOT / mdir).iterdir()):
        if not (d / "road.xodr").exists() or (prefs and not any(d.name.startswith(p) for p in prefs)):
            continue
        p = json.loads((d / "payload.json").read_text(encoding="utf-8"))
        t0 = time.time()
        try:
            world = client.generate_opendrive_world((d / "road.xodr").read_text(encoding="utf-8"), PARAMS)
        except RuntimeError as exc:
            print(d.name, "GENERATE FAILED", exc)
            continue
        gen = time.time() - t0
        settings = world.get_settings()
        settings.synchronous_mode, settings.fixed_delta_seconds = True, 0.05
        world.apply_settings(settings)
        m = world.get_map()
        topo = m.get_topology()
        roads = {w.road_id for w in m.generate_waypoints(5.0)}
        out = [f"{d.name} gen {gen:4.1f}s roads {len(roads)} topo {len(topo)}"]
        bp = world.get_blueprint_library().find("vehicle.audi.a2")
        for name in ("Ego", "Actor"):
            tr, pl = p["log"].get(name), p["placement"].get(name, {})
            if not tr or tr.get("kind") != "car":
                continue
            loc = carla.Location(x=tr["x"][0], y=-tr["y"][0], z=0.0)
            wp = m.get_waypoint(loc, project_to_road=True, lane_type=carla.LaneType.Driving)
            dist = wp.transform.location.distance(loc) if wp else float("nan")
            match = wp is not None and pl.get("mode") == "lane" and wp.road_id == pl["road"] and wp.lane_id == pl["lane"]
            veh = None
            if wp:
                tf = wp.transform
                tf.location.z += 0.5
                veh = world.try_spawn_actor(bp, tf)
            z = "spawn fail"
            if veh:
                for _ in range(40):
                    world.tick()
                z = f"z {veh.get_location().z:+.2f}"
                veh.destroy()
                world.tick()
            out.append(f"{name}: wp r{wp.road_id if wp else '-'} l{wp.lane_id if wp else '-'} "
                       f"(esmini r{pl.get('road')} l{pl.get('lane')}{' ok' if match else ' KHÁC'}) d={dist:.2f} {z}")
        settings.synchronous_mode = False
        world.apply_settings(settings)
        print(" | ".join(out), flush=True)


if __name__ == "__main__":
    main()
