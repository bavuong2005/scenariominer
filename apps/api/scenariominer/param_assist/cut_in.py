"""Mô hình nhanh của cut-in (R46): chiều dọc theo profile, chiều ngang theo đổi làn hình sin."""
from __future__ import annotations

from collections.abc import Mapping

import numpy as np

from ..pipeline_core.detect import DETECTOR_CFG
from ..pipeline_core.logical import GENERATOR_CFG
from . import kinematics as k

EVENT_TYPE = "cut_in"
INPUTS = {  # khóa công khai -> trường của bản ghi logic giữ giá trị đo
    "start_time": "lc_start", "lane_change_duration": "lc_duration", "initial_gap": "gap0",
    "ego_speed": "ego_v0", "actor_speed": "actor_v0",
}
EGO_INPUTS = frozenset({"ego_speed", "initial_gap"})
DERIVED = ("gap_at_lc_start", "ttc_at_lc_start", "min_gap")
INFO_ONLY = ("thw_at_entry",)
UNITS = {"start_time": "s", "lane_change_duration": "s", "initial_gap": "m", "ego_speed": "m/s",
         "actor_speed": "m/s", "gap_at_lc_start": "m", "ttc_at_lc_start": "s", "min_gap": "m",
         "thw_at_entry": "s"}
LABELS = {
    "start_time": "Thời điểm bắt đầu đổi làn",
    "lane_change_duration": "Thời gian đổi làn",
    "initial_gap": "Khoảng cách dọc ban đầu (tâm–tâm, lúc t = 0)",
    "ego_speed": "Tốc độ ego lúc t = 0 (cả đường tốc độ nhân theo)",
    "actor_speed": "Tốc độ xe chen lúc t = 0 (cả đường tốc độ nhân theo)",
    "gap_at_lc_start": "Khoảng hở cản–cản lúc bắt đầu chen",
    "ttc_at_lc_start": "TTC lúc bắt đầu chen; null là không tiếp cận",
    "min_gap": "Khoảng hở cản–cản nhỏ nhất từ lúc bắt đầu chen; ≤ 0 là chồng dọc",
    "thw_at_entry": "THW lúc xe chen vào giữa làn ego",
}
REJECTIONS = ("ACTOR_NOT_AHEAD", "EGO_TOO_SLOW", "NOT_CUT_IN_THW")
RELAXABLE = ("ACTOR_NOT_AHEAD", "EGO_TOO_SLOW", "NOT_CUT_IN_THW")   # điều kiện đúng chuẩn, bỏ được theo yêu cầu (R46)
THRESHOLDS = {"CI_THW_s": DETECTOR_CFG["CI_THW"], "CI_FOLLOWER_V_MIN_mps": DETECTOR_CFG["CI_FOLLOWER_V_MIN"]}


def model(q: Mapping, source: Mapping) -> tuple[dict, list[str], list[tuple[str, float, float]]]:
    """(đại lượng, mã loại riêng của cut-in, [(tên profile, gia tốc, giảm tốc)])."""
    t = k.timeline(q["duration"])
    ego = k.ego_motion(q, t)
    at, av = k.speed_knots(float(q["actor_v0"]), q["actor_profile"], float(q.get("actor_scale", 1.0)))
    v_actor = np.interp(t, at, av)
    dx = float(q["gap0"]) + k.integrate(t, v_actor) - ego["x"]
    clearance = dx - GENERATOR_CFG["VEH_LEN"]

    lc_start, lc_duration = float(q["lc_start"]), float(q["lc_duration"])
    # .xosc: làn đích lệch một làn về phía lat0, AbsoluteLaneChangeAction dạng hình sin
    side = GENERATOR_CFG["LANE_W"] * (1.0 if q["lat0"] > 0 else -1.0)
    tau = np.clip((t - lc_start) / lc_duration, 0.0, 1.0)
    dy = side * (1 - (1 - np.cos(np.pi * tau)) / 2)
    dy_rate = np.gradient(dy, t)
    h_actor = np.arctan2(dy_rate, np.maximum(v_actor, 0.1))
    c = k.conflict(dx, dy, ego["v"], v_actor, h_actor, actor_is_ped=False)

    gap_lc = float(np.interp(lc_start, t, clearance))
    v_ego_lc = float(np.interp(lc_start, t, ego["v"]))
    t_entry = lc_start + lc_duration / 2
    gap_entry = float(np.interp(t_entry, t, clearance))
    v_ego_entry = float(np.interp(t_entry, t, ego["v"]))
    after = t >= lc_start - k.TOL
    thw = round(gap_entry / v_ego_entry, 4) if v_ego_entry > k.TOL else None
    out = dict(
        gap_at_lc_start=round(gap_lc, 4),
        ttc_at_lc_start=k.ttc_at(lc_start, t, clearance, ego["v"], v_actor),
        min_gap=round(float(clearance[after].min()), 4) if after.any() else round(gap_lc, 4),
        thw_at_entry=thw,
        min_ttc=c["min_ttc"], collision=c["collision"], predicted_conflict=c["predicted_conflict"],
    )
    rejections = []
    if gap_lc <= 0:
        rejections.append("ACTOR_NOT_AHEAD")
    if v_ego_lc < DETECTOR_CFG["CI_FOLLOWER_V_MIN"]:
        rejections.append("EGO_TOO_SLOW")
    if gap_entry < 0 or thw is None or thw > DETECTOR_CFG["CI_THW"]:
        rejections.append("NOT_CUT_IN_THW")
    slopes = [("vehicle",) + ego["slopes"], ("vehicle",) + k.max_slopes(at, av)]
    return out, rejections, slopes
