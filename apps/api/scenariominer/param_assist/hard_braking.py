"""Mô hình nhanh của hard braking (R46): xe trước cùng làn đi theo 3 pha của `.xosc`."""
from __future__ import annotations

from collections.abc import Mapping

import numpy as np

from ..pipeline_core.detect import DETECTOR_CFG
from ..pipeline_core.logical import GENERATOR_CFG
from . import kinematics as k

EVENT_TYPE = "hard_braking"
INPUTS = {
    "start_time": "t_event", "speed_before": "brake_v_start", "speed_after": "brake_v_end",
    "brake_duration": "event_dur", "ego_speed": "ego_v0", "initial_gap": "gap0",
}
EGO_INPUTS = frozenset({"ego_speed", "initial_gap"})
DERIVED = ("brake_decel", "gap_at_brake_start", "ttc_at_brake_start", "min_gap")
INFO_ONLY = ()
UNITS = {"start_time": "s", "speed_before": "m/s", "speed_after": "m/s", "brake_duration": "s",
         "ego_speed": "m/s", "initial_gap": "m", "brake_decel": "m/s²", "gap_at_brake_start": "m",
         "ttc_at_brake_start": "s", "min_gap": "m"}
LABELS = {
    "start_time": "Thời điểm xe trước bắt đầu phanh",
    "speed_before": "Tốc độ xe trước lúc bắt đầu phanh",
    "speed_after": "Tốc độ xe trước sau khi phanh",
    "brake_duration": "Thời gian phanh",
    "ego_speed": "Tốc độ ego (xe phía sau) lúc t = 0 (cả đường tốc độ nhân theo)",
    "initial_gap": "Khoảng cách dọc ban đầu tới xe trước (tâm–tâm, lúc t = 0)",
    "brake_decel": "Gia tốc chậm dần trung bình của xe trước",
    "gap_at_brake_start": "Khoảng hở cản–cản lúc xe trước bắt đầu phanh",
    "ttc_at_brake_start": "TTC lúc xe trước bắt đầu phanh; null là không tiếp cận",
    "min_gap": "Khoảng hở cản–cản nhỏ nhất từ lúc phanh; ≤ 0 là chồng dọc",
}
REJECTIONS = ("ACTOR_NOT_AHEAD", "NOT_HARD_BRAKING")
RELAXABLE = ("ACTOR_NOT_AHEAD", "NOT_HARD_BRAKING")   # điều kiện đúng chuẩn, bỏ được theo yêu cầu (R46)
BRAKE_DECEL_MIN = -DETECTOR_CFG["BRAKE_THR"]     # 3 m/s²
BRAKE_V0_MIN = DETECTOR_CFG["BRAKE_MIN_V0"]       # 5 m/s
THRESHOLDS = {"BRAKE_DECEL_MIN_mps2": BRAKE_DECEL_MIN, "BRAKE_MIN_V0_mps": BRAKE_V0_MIN}
RATE_MIN = 0.5    # .xosc: phanh dạng rate, tối thiểu 0,5 m/s²
RAMP_MIN = 0.1    # .xosc: dynamics linear tối thiểu 0,1 s


def lead_knots(q: Mapping) -> tuple[np.ndarray, np.ndarray]:
    """Tốc độ xe trước: Init `actor_v0` → `speed_before` lúc `start_time` → phanh tới `speed_after`
    → giữ tới hết pha phanh → `actor_v1` lúc hết cửa sổ (như `build_xosc`)."""
    t_event, dur = float(q["t_event"]), float(q["event_dur"])
    v_start, decel = float(q["brake_v_start"]), float(q["brake_decel"])
    v_after = max(v_start - decel * dur, 0.0)
    t_reach = t_event + (v_start - v_after) / max(decel, RATE_MIN)
    t3 = t_event + dur
    pts = [(0.0, float(q["actor_v0"])), (max(t_event, RAMP_MIN), v_start), (t_reach, v_after)]
    if t3 > t_reach + k.TOL:
        pts.append((t3, v_after))
    pts.append((max(float(q["duration"]), t3 + RAMP_MIN), max(float(q["actor_v1"]), 0.0)))
    times, speeds = [], []
    for time, speed in pts:     # mốc trùng thời điểm: giữ mốc sau, như hành động override
        if times and time <= times[-1] + k.TOL:
            times[-1], speeds[-1] = max(times[-1], time), speed
            continue
        times.append(time)
        speeds.append(speed)
    return np.array(times), np.array(speeds)


def model(q: Mapping, source: Mapping) -> tuple[dict, list[str], list[tuple[str, float, float]]]:
    t = k.timeline(q["duration"])
    ego = k.ego_motion(q, t)
    lt, lv = lead_knots(q)
    v_lead = np.interp(t, lt, lv)
    dx = float(q["gap0"]) + k.integrate(t, v_lead) - ego["x"]
    clearance = dx - GENERATOR_CFG["VEH_LEN"]
    c = k.conflict(dx, np.zeros_like(dx), ego["v"], v_lead, np.zeros_like(dx), actor_is_ped=False)

    t_event = float(q["t_event"])
    gap_brake = float(np.interp(t_event, t, clearance))
    after = t >= t_event - k.TOL
    decel = float(q["brake_decel"])
    out = dict(
        brake_decel=round(decel, 4),
        gap_at_brake_start=round(gap_brake, 4),
        ttc_at_brake_start=k.ttc_at(t_event, t, clearance, ego["v"], v_lead),
        min_gap=round(float(clearance[after].min()), 4) if after.any() else round(gap_brake, 4),
        min_ttc=c["min_ttc"], collision=c["collision"], predicted_conflict=c["predicted_conflict"],
    )
    rejections = []
    if gap_brake <= 0:
        rejections.append("ACTOR_NOT_AHEAD")
    # Ngưỡng detector; log có giá trị thấp hơn (trung bình trên cả event) thì lấy giá trị log.
    src_decel = float(source.get("brake_decel") or BRAKE_DECEL_MIN)
    src_v0 = float(source.get("brake_v_start") or BRAKE_V0_MIN)
    if (decel < min(BRAKE_DECEL_MIN, src_decel) - 1e-6
            or float(q["brake_v_start"]) < min(BRAKE_V0_MIN, src_v0) - 1e-6):
        rejections.append("NOT_HARD_BRAKING")
    slopes = [("vehicle",) + ego["slopes"], ("vehicle",) + k.max_slopes(lt, lv)]
    return out, rejections, slopes
