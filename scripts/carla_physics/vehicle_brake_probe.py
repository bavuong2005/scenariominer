"""Đo phanh và hệ truyền động của mẫu xe CARLA (cơ sở của R40: Audi A2 + hệ truyền động một cấp).

usage (trong carla-worker, server CARLA đang chạy, nên dùng -nullrhi):
  python vehicle_brake_probe.py <straight_road.xodr> [model[+drivetrain] ...]
  ví dụ: python vehicle_brake_probe.py straight_road.xodr vehicle.tesla.model3 vehicle.audi.a2 vehicle.audi.a2+single

Mỗi biến thể, trên đường thẳng, đồng bộ 20 Hz:
1. như ScenarioRunner: đặt vận tốc 11 m/s bằng set_target_velocity rồi ga 0,5 trong 2 s; tốc độ thấp nhất cho
   thấy xe có tụt do vào số 1 không (A2 nguyên bản tụt còn 5-6 m/s);
2. xe tự tăng ga tới 10 m/s rồi phanh 0,3 / 1,0 tới khi dừng: giảm tốc trung bình và số tick < -10 m/s²
   (tốc độ tính từ vị trí như physics_check). Tesla Model 3 bó cứng dưới ~5 m/s, ~-27 m/s² vài tick.
`+single` áp hệ truyền động một cấp của controller R40 (`use_single_gear`); `+<model khác>` mượn truyền động
của model đó. Script tự dọn actor (apply_batch_sync) và trả world về chế độ bất đồng bộ.
"""
import ast
import math
import os
import sys
from pathlib import Path

import carla
from scenariominer.pipeline_core.carla_review import CONTROLLER_FILE


def _controller_constants(names=("SINGLE_GEAR", "SINGLE_GEAR_TORQUE")) -> dict:
    """Đọc hằng số hệ truyền động từ file controller R40 (file đó cần srunner nên không import thẳng)."""
    tree = ast.parse(Path(CONTROLLER_FILE).read_text(encoding="utf-8"))
    return {node.targets[0].id: ast.literal_eval(node.value) for node in tree.body
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) in names}


_CONST = _controller_constants()
SINGLE_GEAR, SINGLE_GEAR_TORQUE = _CONST["SINGLE_GEAR"], _CONST["SINGLE_GEAR_TORQUE"]

DT = 0.05
client = carla.Client(os.getenv("CARLA_HOST", "host.docker.internal"), int(os.getenv("CARLA_PORT", "2000")))
client.set_timeout(60)


def destroy(actor):
    client.apply_batch_sync([carla.command.DestroyActor(actor.id)])


def main():
    xodr = Path(sys.argv[1]).read_text(encoding="utf-8")
    variants = sys.argv[2:] or ["vehicle.tesla.model3", "vehicle.audi.a2", "vehicle.audi.a2+single"]
    world = client.generate_opendrive_world(xodr, carla.OpendriveGenerationParameters(2.0, 50.0, 1.0, 0.6, True, True))
    settings = world.get_settings()
    settings.synchronous_mode, settings.fixed_delta_seconds = True, DT
    world.apply_settings(settings)
    lib, town = world.get_blueprint_library(), world.get_map()

    def drivetrain(model):
        a = world.spawn_actor(lib.find(model), town.get_spawn_points()[0])
        pc = a.get_physics_control()
        destroy(a)
        world.tick()
        return dict(forward_gears=pc.forward_gears, final_ratio=pc.final_ratio,
                    gear_switch_time=pc.gear_switch_time, max_rpm=pc.max_rpm, torque_curve=pc.torque_curve)

    def spawn(model, dt):
        tf = town.get_waypoint(carla.Location(x=5.0, y=1.75, z=0.5)).transform
        tf.location.z += 0.3
        a = world.spawn_actor(lib.find(model), tf)
        if dt:
            pc = a.get_physics_control()
            if dt == "single":
                pc.forward_gears = [carla.GearPhysicsControl(ratio=1.0, down_ratio=0.0, up_ratio=0.0)]
                for k, v in SINGLE_GEAR.items():
                    setattr(pc, k, v)
                pc.torque_curve = [carla.Vector2D(rpm, tq) for rpm, tq in SINGLE_GEAR_TORQUE]
            else:
                for k, v in drivetrain(dt).items():
                    setattr(pc, k, v)
            a.apply_physics_control(pc)
        for _ in range(30):
            world.tick()
        return a

    def speeds(a, n, control):
        locs = [a.get_location()]
        for _ in range(n):
            a.apply_control(control)
            world.tick()
            locs.append(a.get_location())
        return [locs[i].distance(locs[i - 1]) / DT for i in range(1, len(locs))]

    try:
        for variant in variants:
            model, _, dt = variant.partition("+")
            a = spawn(model, dt)
            yaw = math.radians(a.get_transform().rotation.yaw)
            a.set_target_velocity(carla.Vector3D(11 * math.cos(yaw), 11 * math.sin(yaw), 0))
            v = speeds(a, 40, carla.VehicleControl(throttle=0.5))
            destroy(a)
            world.tick()
            out = [f"{variant:34s} | đặt 11 m/s rồi ga 0,5: thấp nhất {min(v[2:]):5.2f}, sau 2 s {v[-1]:5.2f} m/s"]
            for brake in (0.3, 1.0):
                a = spawn(model, dt)
                n = 0
                while math.hypot(a.get_velocity().x, a.get_velocity().y) < 10 and n < 400:
                    a.apply_control(carla.VehicleControl(throttle=0.6))
                    world.tick()
                    n += 1
                v = speeds(a, 80, carla.VehicleControl(throttle=0.0, brake=brake))
                dv = [(v[i] - v[i - 1]) / DT for i in range(1, len(v))]
                stop = next((i for i, x in enumerate(v) if x < 0.05), len(v))
                mean = (v[0] - v[stop - 1]) / max((stop - 1) * DT, DT)
                out.append(f"phanh {brake}: TB {mean:4.1f} m/s², tick < -10: {sum(x < -10 for x in dv[:stop - 1])}")
                destroy(a)
                world.tick()
            print(" | ".join(out), flush=True)
    finally:
        settings.synchronous_mode, settings.fixed_delta_seconds = False, None
        world.apply_settings(settings)


if __name__ == "__main__":
    main()
