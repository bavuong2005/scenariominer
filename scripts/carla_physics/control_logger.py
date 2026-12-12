"""Ghi điều khiển + động học của Ego/Actor ở mỗi tick CARLA trong lúc ScenarioRunner chạy.

Chạy như client thứ hai bên cạnh scenario_runner.py (--sync); không tự tick world. CSV ra là đầu vào của
`python -m scenariominer.pipeline_core.physics_check carla` (R14a) và của `compare_case.py`.
Mỗi dòng: một actor ở một tick (vị trí, hướng, tốc độ, gia tốc, lệnh ga/phanh/lái hoặc lệnh người đi bộ,
va chạm từ `sensor.other.collision` gắn vào mỗi xe).

usage: python control_logger.py --host H --port 2000 --out control_log.csv [--no-render] [--seconds 180]
"""
import argparse
import csv
import math
import os
import time

import carla

ROLES = {"Ego", "Actor"}
FIELDS = ["frame", "sim_time", "role", "type_id", "throttle", "brake", "steer", "hand_brake", "gear",
          "walker_speed", "walker_dir_x", "walker_dir_y", "x", "y", "yaw_deg", "speed",
          "a_long", "a_lat", "ang_vel_z_deg", "collision_with"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="host.docker.internal")
    ap.add_argument("--port", type=int, default=2000)
    ap.add_argument("--out", default="control_log.csv")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--seconds", type=float, default=180)
    args = ap.parse_args()

    client = carla.Client(args.host, args.port)
    client.set_timeout(20)
    print("server", client.get_server_version(), flush=True)

    rows, collisions, sensors = [], {}, {}
    state = {"world_id": None, "cb": None}

    def on_tick(snapshot):
        world = client.get_world()
        for actor in world.get_actors():
            role = actor.attributes.get("role_name")
            if role not in ROLES or not actor.type_id.startswith(("vehicle.", "walker.")):
                continue
            tf, v, a = actor.get_transform(), actor.get_velocity(), actor.get_acceleration()
            fwd, right = tf.get_forward_vector(), tf.get_right_vector()
            row = dict(frame=snapshot.frame, sim_time=round(snapshot.timestamp.elapsed_seconds, 4),
                       role=role, type_id=actor.type_id, x=round(tf.location.x, 3), y=round(tf.location.y, 3),
                       yaw_deg=round(tf.rotation.yaw, 2), speed=round(math.hypot(v.x, v.y), 3),
                       a_long=round(a.x * fwd.x + a.y * fwd.y, 3), a_lat=round(a.x * right.x + a.y * right.y, 3),
                       ang_vel_z_deg=round(actor.get_angular_velocity().z, 2),
                       collision_with=collisions.pop(actor.id, ""))
            c = actor.get_control()
            if isinstance(c, carla.VehicleControl):
                row.update(throttle=round(c.throttle, 3), brake=round(c.brake, 3), steer=round(c.steer, 3),
                           hand_brake=c.hand_brake, gear=c.gear)
            else:
                row.update(walker_speed=round(c.speed, 3), walker_dir_x=round(c.direction.x, 3),
                           walker_dir_y=round(c.direction.y, 3))
            rows.append(row)
            if actor.type_id.startswith("vehicle.") and actor.id not in sensors:
                bp = world.get_blueprint_library().find("sensor.other.collision")
                s = world.spawn_actor(bp, carla.Transform(), attach_to=actor)
                s.listen(lambda e, aid=actor.id: collisions.__setitem__(aid, e.other_actor.type_id))
                sensors[actor.id] = s

    deadline = time.monotonic() + args.seconds
    seen_actors = False
    while time.monotonic() < deadline:
        try:
            world = client.get_world()
            if world.id != state["world_id"]:
                state["world_id"] = world.id
                if args.no_render:
                    settings = world.get_settings()   # keep ScenarioRunner's sync settings
                    settings.no_rendering_mode = True
                    world.apply_settings(settings)
                state["cb"] = world.on_tick(on_tick)
                print("attached to world", world.id, world.get_map().name, flush=True)
            seen_actors = seen_actors or bool(rows)
            if seen_actors and not any(a.attributes.get("role_name") in ROLES for a in world.get_actors()):
                break   # scenario finished, actors destroyed
        except RuntimeError as exc:
            print("retry:", exc, flush=True)
        time.sleep(0.5)

    try:
        if state["cb"] is not None:
            client.get_world().remove_on_tick(state["cb"])
    except RuntimeError:
        pass
    for s in sensors.values():
        try:
            s.destroy()
        except RuntimeError:
            pass
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to {args.out}", flush=True)


if __name__ == "__main__":
    main()
    # Thoát ngay: luồng nền của client CARLA có thể làm "terminate called without an active exception"
    # khi Python dọn dẹp, dù CSV đã ghi xong.
    os._exit(0)
