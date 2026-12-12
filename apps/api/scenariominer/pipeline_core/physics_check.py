"""Kiểm tra vật lý sau mô phỏng (R14a).

Đầu vào là quỹ đạo dạng `trajectory.json` (`entities.{Ego,Actor}.{t,x,y,h,speed}`), cùng dạng esmini đã lưu.
Kết quả chỉ là cảnh báo: không đổi `sim_status`, không chặn gửi duyệt.

Gia tốc và jerk tính từ vị trí đã làm mượt (Savitzky-Golay), không đạo hàm thẳng tốc độ thô: nhiễu
±0,2 m/s mỗi tick 0,05 s đủ tạo jerk giả ~150 m/s³. Bước nhảy tốc độ/vị trí thì xét trên dữ liệu thô.

CLI:
  python -m scenariominer.pipeline_core.physics_check trajectory <trajectory.json>
  python -m scenariominer.pipeline_core.physics_check carla <control_log.csv> [--reference trajectory.json]
"""
import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
from scipy.signal import savgol_filter

from .logical import GENERATOR_CFG

LIMITS_PATH = Path(__file__).with_name("physics_limits.json")
ROLES = ("Ego", "Actor")


def load_limits(path: Path = LIMITS_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


PHYSICS_LIMITS = load_limits()


def _arr(entity: dict, key: str) -> np.ndarray | None:
    v = entity.get(key)
    return None if v is None else np.asarray(v, dtype=float)


def _window(n: int, dt: float, limits: dict) -> int:
    w = int(round(limits["smooth_window_s"] / dt)) | 1          # số lẻ
    w = min(w, n if n % 2 else n - 1)
    return w if w > limits["smooth_poly"] + 1 else 0


def kinematics(entity: dict, dt: float, limits: dict) -> dict | None:
    """Tốc độ, gia tốc dọc/ngang, jerk từ vị trí đã làm mượt. None nếu quá ít mẫu."""
    x, y = _arr(entity, "x"), _arr(entity, "y")
    if x is None or y is None or dt <= 0:
        return None
    w = _window(len(x), dt, limits)
    if not w:
        return None
    p = limits["smooth_poly"]
    vx, vy = (savgol_filter(a, w, p, deriv=1, delta=dt) for a in (x, y))
    ax, ay = (savgol_filter(a, w, p, deriv=2, delta=dt) for a in (x, y))
    v = np.hypot(vx, vy)
    moving = v >= limits["min_moving_speed"]
    safe_v = np.where(moving, v, 1.0)
    a_long = np.where(moving, (vx * ax + vy * ay) / safe_v, 0.0)
    a_lat = np.where(moving, (vx * ay - vy * ax) / safe_v, 0.0)
    jerk = savgol_filter(a_long, w, p, deriv=1, delta=dt)
    return dict(v=v, a_long=a_long, a_lat=a_lat, jerk=jerk, moving=moving)


def _violation(code, actor, values, t, limit, unit, mask) -> dict | None:
    if not mask.any():
        return None
    idx = np.flatnonzero(mask)
    worst = idx[np.argmax(np.abs(values[idx]))]
    return dict(code=code, actor=actor, value=round(float(values[worst]), 3), limit=limit, unit=unit,
                t=round(float(t[worst]), 2), count=int(mask.sum()))


def _box_corners(x, y, h, length, width):
    """Bốn góc hộp bao (n, 4, 2), tâm (x, y), hướng h (rad)."""
    c, s = np.cos(h), np.sin(h)
    hl, hw = length / 2, width / 2
    local = np.array([[hl, hw], [hl, -hw], [-hl, -hw], [-hl, hw]])
    rx = c[:, None] * local[:, 0] - s[:, None] * local[:, 1]
    ry = s[:, None] * local[:, 0] + c[:, None] * local[:, 1]
    return np.stack([x[:, None] + rx, y[:, None] + ry], axis=-1)


def boxes_overlap(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Định lý trục tách cho hai dãy hình chữ nhật (n, 4, 2) → (n,) bool."""
    overlap = np.ones(len(a), dtype=bool)
    for box in (a, b):
        for i in (0, 1):
            edge = box[:, i + 1] - box[:, i]
            axis = np.stack([-edge[:, 1], edge[:, 0]], axis=-1)
            pa = np.einsum("nkd,nd->nk", a, axis)
            pb = np.einsum("nkd,nd->nk", b, axis)
            overlap &= (pa.max(1) >= pb.min(1)) & (pb.max(1) >= pa.min(1))
    return overlap


def _collision(ego: dict, actor: dict, actor_kind: str, cfg) -> dict | None:
    te, ta = np.round(_arr(ego, "t"), 3), np.round(_arr(actor, "t"), 3)
    common, ie, ia = np.intersect1d(te, ta, return_indices=True)
    if not len(common):
        return None
    size = cfg["PED_SIZE"]
    a_len, a_wid = (size, size) if actor_kind == "pedestrian" else (cfg["VEH_LEN"], cfg["VEH_WID"])

    def heading(e, idx):
        h = _arr(e, "h")
        return h[idx] if h is not None else np.zeros(len(idx))

    eb = _box_corners(_arr(ego, "x")[ie], _arr(ego, "y")[ie], heading(ego, ie), cfg["VEH_LEN"], cfg["VEH_WID"])
    ab = _box_corners(_arr(actor, "x")[ia], _arr(actor, "y")[ia], heading(actor, ia), a_len, a_wid)
    hit = boxes_overlap(eb, ab)
    if not hit.any():
        return None
    first = int(np.argmax(hit))
    code = "INIT_OVERLAP" if first == 0 else "COLLISION"
    return dict(code=code, actor="Ego+Actor", value=None, limit=None, unit=None,
                t=round(float(common[first]), 2), count=int(hit.sum()))


def _skip(actor: str, check: str, reason: str) -> dict:
    return dict(actor=actor, check=check, reason=reason)


def check_entity(name: str, entity: dict, kind: str, dt: float, limits: dict) -> tuple[list, dict, list]:
    """-> (vi phạm, metrics, phần chưa kiểm được). Thiếu dữ liệu không được tính là đạt (R14a)."""
    t = _arr(entity, "t")
    out, metrics, unchecked = [], {}, []
    if t is None or len(t) < 2:
        return out, metrics, [_skip(name, "all", "ít hơn 2 mẫu")]
    lim = limits["pedestrian" if kind == "pedestrian" else "vehicle"]
    step_dt = np.diff(t)
    ok_dt = step_dt > 1e-6
    speed = _arr(entity, "speed")
    if speed is not None:                                   # bước nhảy trên dữ liệu thô
        jump = np.zeros_like(step_dt)
        jump[ok_dt] = np.abs(np.diff(speed))[ok_dt] / step_dt[ok_dt]
        out.append(_violation("SPEED_JUMP", name, jump, t[1:], lim["speed_jump_accel"], "m/s²",
                              jump > lim["speed_jump_accel"]))
        dist = np.hypot(np.diff(_arr(entity, "x")), np.diff(_arr(entity, "y")))
        allowed = (np.maximum(speed[:-1], speed[1:]) * step_dt * limits["position_jump_factor"]
                   + limits["position_jump_margin_m"])
        out.append(_violation("POSITION_JUMP", name, dist, t[1:], None, "m", dist > allowed))
        metrics["max_speed"] = round(float(speed.max()), 3)
    else:
        unchecked.append(_skip(name, "jump", "thiếu tốc độ"))
    k = kinematics(entity, dt, limits)
    if k is None:
        unchecked.append(_skip(name, "kinematics", "quá ít mẫu, thiếu vị trí hoặc thiếu dt"))
    else:
        a, mv = k["a_long"], k["moving"]
        metrics.update(max_accel=round(float(a.max()), 3), max_decel=round(float(-a.min()), 3))
        if kind == "pedestrian":
            out.append(_violation("PED_SPEED_EXCEEDED", name, k["v"], t, lim["speed_max"], "m/s",
                                  k["v"] > lim["speed_max"]))
            out.append(_violation("PED_ACCEL_EXCEEDED", name, a, t, lim["accel_max"], "m/s²",
                                  mv & (np.abs(a) > lim["accel_max"])))
        else:
            mu_g = lim["friction_mu"] * limits["g"]
            total = np.hypot(a, k["a_lat"])
            metrics.update(max_lat_accel=round(float(np.abs(k["a_lat"]).max()), 3),
                           max_friction_ratio=round(float(total.max() / mu_g), 3),
                           max_jerk=round(float(np.abs(k["jerk"][mv]).max()) if mv.any() else 0.0, 3))
            out.append(_violation("ACCEL_EXCEEDED", name, a, t, lim["accel_max"], "m/s²",
                                  mv & (a > lim["accel_max"])))
            out.append(_violation("DECEL_EXCEEDED", name, a, t, -lim["decel_max"], "m/s²",
                                  mv & (a < -lim["decel_max"])))
            out.append(_violation("FRICTION_EXCEEDED", name, total, t, round(mu_g, 3), "m/s²",
                                  mv & (total > mu_g)))
            out.append(_violation("JERK_EXCEEDED", name, k["jerk"], t, lim["jerk_max"], "m/s³",
                                  mv & (np.abs(k["jerk"]) > lim["jerk_max"])))
    return [v for v in out if v], metrics, unchecked


def _status(violations: list, unchecked: list) -> str:
    return "warning" if violations else ("unknown" if unchecked else "passed")


def check_trajectory(trajectory: dict | None, limits: dict | None = None, cfg=GENERATOR_CFG) -> dict:
    """Kiểm tra một quỹ đạo. `status`: warning (có vi phạm) | unknown (không có quỹ đạo, hoặc chưa kiểm đủ
    mà không thấy vi phạm; xem `unchecked`) | passed (đã kiểm đủ cả hai actor, không vi phạm)."""
    limits = limits or PHYSICS_LIMITS
    base = dict(version=limits["version"], status="unknown", violations=[], metrics={}, unchecked=[])
    if not trajectory or not trajectory.get("entities"):
        return base
    ents = trajectory["entities"]
    dt = float(trajectory.get("dt") or 0)
    actor_kind = trajectory.get("actor_kind", "car")
    violations, metrics, unchecked = [], {}, []
    for name in ROLES:
        if name in ents:
            kind = "pedestrian" if name == "Actor" and actor_kind == "pedestrian" else "car"
            v, m, u = check_entity(name, ents[name], kind, dt, limits)
            violations += v
            metrics[name] = m
            unchecked += u
        else:
            unchecked.append(_skip(name, "all", "không có trong quỹ đạo"))
    if all(name in ents for name in ROLES):
        hit = _collision(ents["Ego"], ents["Actor"], actor_kind, cfg)
        if hit:
            violations.insert(0, hit)
    else:
        unchecked.append(_skip("Ego+Actor", "collision", "thiếu Ego hoặc Actor"))
    return dict(base, status=_status(violations, unchecked), violations=violations, metrics=metrics,
                unchecked=unchecked)


# ---------------------------------------------------------------- CARLA (CLI, ngoài luồng Run)

CARLA_MOVING_SPEED = 0.3   # m/s; dưới mức này coi actor CARLA còn đứng yên lúc spawn
CARLA_INIT_WINDOW_S = 0.15   # ScenarioRunner có thể đặt vận tốc khởi tạo cho các xe lệch nhau 1–2 tick


def carla_csv_to_trajectory(path: Path) -> dict:
    """CSV của control_logger (mỗi tick một dòng/actor) → dạng trajectory.json.

    Bỏ dòng trùng (frame, role). CARLA không spawn được xe đang chạy: ScenarioRunner spawn xe đứng yên rồi
    đặt vận tốc khởi tạo (`set_target_velocity`), các xe có thể lệch nhau 1–2 tick. Bước 0 → v0 trong một
    tick, trong `CARLA_INIT_WINDOW_S` kể từ actor đầu tiên chuyển động, là điều kiện ban đầu của kịch bản,
    không phải chuyển động trong kịch bản. Mốc 0 (ứng với t = 0 của esmini) là tick actor cuối cùng nhận vận
    tốc khởi tạo; phần trước đó nằm ngoài quỹ đạo, các actor này ghi ở `init_velocity` (actor → v0).
    """
    rows = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            key = (int(r["frame"]), r["role"])
            if key in rows and not r.get("collision_with"):   # dòng trùng: giữ va chạm đã ghi ở bản trước
                r["collision_with"] = rows[key].get("collision_with", "")
            rows[key] = r
    frames = sorted({fr for fr, _ in rows})
    sim_time = {fr: float(next(r["sim_time"] for (f2, _), r in rows.items() if f2 == fr)) for fr in frames}
    def speed(fr, role):
        return float(rows[(fr, role)]["speed"]) if (fr, role) in rows else None

    moving = [fr for (fr, _), r in rows.items() if float(r["speed"]) > CARLA_MOVING_SPEED]
    first = min(moving) if moving else frames[0]
    init_frames = {}                                  # actor → tick nhận vận tốc khởi tạo
    for role in ROLES:
        own = [fr for fr in frames if (speed(fr, role) or 0.0) > CARLA_MOVING_SPEED]
        if not own or sim_time[own[0]] - sim_time[first] > CARLA_INIT_WINDOW_S + 1e-6:
            continue
        i = frames.index(own[0])
        if i > 0 and speed(frames[i - 1], role) is not None and speed(frames[i - 1], role) <= CARLA_MOVING_SPEED:
            init_frames[role] = own[0]
    start = max(init_frames.values(), default=first)
    t0 = sim_time[start]
    entities, actor_kind, init_velocity = {}, "car", {}
    for role in ROLES:
        rs = [rows[(fr, role)] for fr in frames if fr >= start and (fr, role) in rows]
        if not rs:
            continue
        if rs[0]["type_id"].startswith("walker."):
            actor_kind = "pedestrian"
        if role in init_frames:
            init_velocity[role] = round(float(rows[(init_frames[role], role)]["speed"]), 3)
        entities[role] = dict(
            t=[round(float(r["sim_time"]) - t0, 3) for r in rs],
            x=[float(r["x"]) for r in rs], y=[float(r["y"]) for r in rs],
            h=[math.radians(float(r["yaw_deg"])) for r in rs], speed=[float(r["speed"]) for r in rs],
            brake=[float(r["brake"]) if r.get("brake") else None for r in rs],
            collision_with=[r.get("collision_with") or "" for r in rs],
        )
    steps = np.diff(entities["Ego"]["t"]) if "Ego" in entities else np.array([])
    steps = steps[steps > 0]
    return dict(dt=round(float(np.median(steps)), 3) if steps.size else 0.0, actor_kind=actor_kind,
                entities=entities, init_velocity=init_velocity, source="carla")


def tracking_errors(carla: dict, reference: dict, limits: dict | None = None) -> list[dict]:
    """So tốc độ CARLA với quỹ đạo esmini cùng scenario (cùng mốc 0)."""
    limits = limits or PHYSICS_LIMITS
    out = []
    for role in ROLES:
        c, r = carla["entities"].get(role), reference.get("entities", {}).get(role)
        if not c or not r:
            continue
        tc = np.asarray(c["t"])
        tr = np.asarray(r["t"])
        keep = (tc >= tr.min()) & (tc <= tr.max())
        ref_v = np.interp(tc[keep], tr, np.asarray(r["speed"]))
        err = np.asarray(c["speed"])[keep] - ref_v
        times = tc[keep]
        is_ped = role == "Actor" and (carla.get("actor_kind") == "pedestrian" or reference.get("actor_kind") == "pedestrian")
        threshold = limits.get("carla_tracking_ped_speed_error", limits["carla_tracking_speed_error"]) if is_ped else limits["carla_tracking_speed_error"]
        start = None
        for i in range(len(times) + 1):
            exceeds = i < len(times) and abs(err[i]) > threshold
            gap = i > 0 and i < len(times) and times[i] - times[i - 1] > limits.get("carla_tracking_max_gap_s", 0.15)
            if start is not None and (not exceeds or gap):
                end = i - 1
                if times[end] - times[start] + 1e-9 >= limits.get("carla_tracking_duration_s", 0.5):
                    peak = start + int(np.abs(err[start:end + 1]).argmax())
                    out.append(dict(code="TRACKING_ERROR", actor=role, t=float(times[start]),
                                    end_time=float(times[end]), value=float(err[peak]),
                                    limit=threshold, unit="m/s", count=end - start + 1,
                                    carla_speed=float(np.asarray(c["speed"])[keep][peak]),
                                    reference_speed=float(ref_v[peak])))
                start = None
            if exceeds and start is None:
                start = i
    return out


def check_carla(traj: dict, reference: dict | None = None, limits: dict | None = None) -> dict:
    """Kiểm tra quỹ đạo CARLA (CLI): R14a + lệch esmini + cảm biến va chạm + thông tin khởi tạo và phanh."""
    result = check_trajectory(traj, limits)
    if reference is not None:
        result["violations"] += tracking_errors(traj, reference, limits)
    for role, e in traj["entities"].items():           # cảm biến va chạm CARLA (lưới thật, không phải hộp bao)
        hits = [i for i, c in enumerate(e.get("collision_with", [])) if c]
        if hits:
            result["violations"].insert(0, dict(code="COLLISION_SENSOR", actor=role, value=None, limit=None,
                                                unit=None, t=e["t"][hits[0]], count=len(hits),
                                                other=e["collision_with"][hits[0]]))
    for role, v0 in traj.get("init_velocity", {}).items():   # điều kiện ban đầu, không phải vi phạm
        result["metrics"].setdefault(role, {}).update(init_velocity_set=True, init_speed=v0)
    for role, e in traj["entities"].items():
        brakes = [b for b in e.get("brake", []) if b is not None]
        if brakes:
            result["metrics"].setdefault(role, {})["max_brake_cmd"] = max(brakes)
    if traj.get("entities"):
        result["status"] = _status(result["violations"], result["unchecked"])
    return result


def _main():
    ap = argparse.ArgumentParser(description="Kiểm tra vật lý quỹ đạo mô phỏng (R14a).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("trajectory", help="trajectory.json của esmini")
    a.add_argument("path", type=Path)
    b = sub.add_parser("carla", help="CSV của control_logger (CARLA)")
    b.add_argument("path", type=Path)
    b.add_argument("--reference", type=Path, help="trajectory.json esmini của cùng scenario")
    args = ap.parse_args()
    if args.cmd == "trajectory":
        result = check_trajectory(json.loads(args.path.read_text(encoding="utf-8")))
    else:
        reference = json.loads(args.reference.read_text(encoding="utf-8")) if args.reference else None
        result = check_carla(carla_csv_to_trajectory(args.path), reference)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    _main()
