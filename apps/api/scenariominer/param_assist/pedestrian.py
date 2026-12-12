"""Mô hình nhanh của người đi bộ (R46): đi theo polyline của generator (R42) với tốc độ profile."""
from __future__ import annotations

from collections.abc import Mapping

import numpy as np

from ..pipeline_core.logical import GENERATOR_CFG
from ..pipeline_core.physics_check import PHYSICS_LIMITS
from ..pipeline_core.xosc_gen import lane_y, ped_polyline
from . import kinematics as k

EVENT_TYPE = "pedestrian_crossing"
INPUTS = {"ego_speed": "ego_v0", "pedestrian_speed": "ped_v", "initial_distance": "gap0"}
EGO_INPUTS = frozenset({"ego_speed", "initial_distance"})
DERIVED = ("ttc_at_entry", "closest_distance", "ped_speed_max")
INFO_ONLY = ()
UNITS = {"ego_speed": "m/s", "pedestrian_speed": "m/s", "initial_distance": "m",
         "ttc_at_entry": "s", "closest_distance": "m", "ped_speed_max": "m/s"}
LABELS = {
    "ego_speed": "Tốc độ ego lúc t = 0 (cả đường tốc độ nhân theo)",
    "pedestrian_speed": "Tốc độ trung bình của người đi bộ khi băng qua (cả đường tốc độ nhân theo)",
    "initial_distance": "Khoảng cách dọc ban đầu từ ego tới người đi bộ (cả đường đi dời theo)",
    "ttc_at_entry": "TTC lúc người đi bộ lần đầu vào hành lang đường đi của ego; null là không vào phía trước",
    "closest_distance": "Khoảng cách tâm nhỏ nhất giữa ego và người đi bộ",
    "ped_speed_max": "Tốc độ lớn nhất của người đi bộ",
}
REJECTIONS = ("PED_SPEED_EXCEEDED",)
RELAXABLE = ()   # điều kiện đúng chuẩn, bỏ được theo yêu cầu (R46)
PED_SPEED_MAX = PHYSICS_LIMITS["pedestrian"]["speed_max"]
THRESHOLDS = {"PED_SPEED_MAX_mps": PED_SPEED_MAX}


def path_xy(q: Mapping) -> np.ndarray:
    """Polyline người đi bộ trong khung của ego lúc t = 0 (ego ở gốc, hướng +x)."""
    pts = np.array([(x, y) for x, y, _ in ped_polyline(q)], dtype=float)
    return pts - np.array([GENERATOR_CFG["S0"], lane_y(-1)])


def model(q: Mapping, source: Mapping) -> tuple[dict, list[str], list[tuple[str, float, float]]]:
    t = k.timeline(q["duration"])
    ego = k.ego_motion(q, t)
    scale = float(q.get("actor_scale", 1.0))
    pt, pv = k.speed_knots(float(q["actor_v0"]) * scale, q["actor_profile"], scale)
    v_ped = np.interp(t, pt, pv)
    walked = k.integrate(t, v_ped)

    pts = path_xy(q)
    seg = np.diff(pts, axis=0)
    seg_len = np.hypot(seg[:, 0], seg[:, 1])
    arc = np.concatenate(([0.0], np.cumsum(seg_len)))
    s = np.minimum(walked, arc[-1])
    px, py = np.interp(s, arc, pts[:, 0]), np.interp(s, arc, pts[:, 1])
    idx = np.clip(np.searchsorted(arc, s, side="right") - 1, 0, len(seg) - 1)
    heading = np.arctan2(seg[idx, 1], seg[idx, 0])

    dx, dy = px - ego["x"], py
    c = k.conflict(dx, dy, ego["v"], v_ped, heading, actor_is_ped=True)
    half_l, half_w = k.half_sizes(actor_is_ped=True)
    inside = np.flatnonzero(np.abs(dy) < half_w)
    ttc_entry = None
    if inside.size:
        i = int(inside[0])
        closing = float(ego["v"][i] - v_ped[i] * np.cos(heading[i]))
        if dx[i] > 0 and closing > k.CLOSING_MIN:
            ttc_entry = round(max(float(dx[i]) - half_l, 0.0) / closing, 4)
    speed_max = float(pv.max()) if pv.size else 0.0
    out = dict(
        ttc_at_entry=ttc_entry,
        closest_distance=round(c["closest"], 4),
        ped_speed_max=round(speed_max, 4),
        min_ttc=c["min_ttc"], collision=c["collision"], predicted_conflict=c["predicted_conflict"],
    )
    rejections = []
    if speed_max > PED_SPEED_MAX + 1e-6:
        rejections.append("PED_SPEED_EXCEEDED")
    slopes = [("vehicle",) + ego["slopes"], ("pedestrian",) + k.max_slopes(pt, pv)]
    return out, rejections, slopes
