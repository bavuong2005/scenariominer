"""Phần chung của mô hình động học nhanh (R46).

Tái hiện cách `.xosc` đặt tốc độ: Init lấy `v0`, mỗi mốc của profile chuyển tuyến tính tới
`tốc độ log × hệ số`. Ego đi thẳng ở tâm làn của mẫu đường thẳng, không phản ứng.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np

from ..pipeline_core.logical import GENERATOR_CFG
from ..pipeline_core.simulate import ttc_level

DT = 0.02           # s, bước tích phân
CLOSING_MIN = 0.1   # m/s, cùng ngưỡng tốc độ tiếp cận của simulate.min_ttc
TOL = 1e-9


def timeline(duration: float) -> np.ndarray:
    return np.arange(0.0, float(duration) + DT / 2, DT)


def speed_knots(v0: float, profile: Sequence, scale: float) -> tuple[np.ndarray, np.ndarray]:
    """Mốc tốc độ như `.xosc`: mốc đầu là Init `v0`, các mốc sau là tốc độ log nhân hệ số."""
    times = np.array([float(p[0]) for p in profile], dtype=float)
    speeds = np.array([float(p[1]) * scale for p in profile], dtype=float)
    if times.size == 0 or times[0] > TOL:
        times, speeds = np.insert(times, 0, 0.0), np.insert(speeds, 0, v0)
    speeds[0] = v0
    return times, speeds


def max_slopes(times: np.ndarray, speeds: np.ndarray) -> tuple[float, float]:
    """(gia tốc lớn nhất, giảm tốc lớn nhất) giữa các mốc, cả hai không âm."""
    if times.size < 2:
        return 0.0, 0.0
    slopes = np.diff(speeds) / np.maximum(np.diff(times), 1e-6)
    return float(max(slopes.max(), 0.0)), float(max(-slopes.min(), 0.0))


def integrate(t: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Quãng đường theo thời gian, tích phân hình thang."""
    return np.concatenate(([0.0], np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(t))))


def ego_motion(q: Mapping, t: np.ndarray) -> dict:
    times, speeds = speed_knots(float(q["ego_v0"]), q["ego_profile"], float(q.get("ego_scale", 1.0)))
    v = np.interp(t, times, speeds)
    return dict(v=v, x=integrate(t, v), slopes=max_slopes(times, speeds))


def half_sizes(actor_is_ped: bool, cfg=GENERATOR_CFG) -> tuple[float, float]:
    """(nửa tổng chiều dài, nửa tổng bề rộng) như simulate.min_ttc."""
    a_len = cfg["PED_SIZE"] if actor_is_ped else cfg["VEH_LEN"]
    a_wid = cfg["PED_SIZE"] if actor_is_ped else cfg["VEH_WID"]
    return (cfg["VEH_LEN"] + a_len) / 2, (cfg["VEH_WID"] + a_wid) / 2


def conflict(dx: np.ndarray, dy: np.ndarray, v_ego: np.ndarray, v_actor: np.ndarray,
             h_actor: np.ndarray, actor_is_ped: bool) -> dict:
    """`min_ttc`, va chạm và khoảng cách nhỏ nhất, cùng công thức `simulate.min_ttc`.

    `dx`, `dy`: vị trí actor trừ ego trong khung đường (ego hướng +x); `h_actor`: hướng actor (rad).
    """
    half_l, half_w = half_sizes(actor_is_ped)
    collision = bool(((np.abs(dx) < half_l) & (np.abs(dy) < half_w)).any())
    ahead = (dx > 0) & (np.abs(dy) < half_w)
    closing = v_ego - v_actor * np.cos(h_actor)
    ttc = np.where(ahead & (closing > CLOSING_MIN),
                   np.maximum(dx - half_l, 0) / np.maximum(closing, CLOSING_MIN), np.inf)
    min_ttc = float(ttc.min()) if ttc.size else float("inf")
    level = ttc_level(min_ttc, collision)
    return dict(min_ttc=round(min_ttc, 4) if np.isfinite(min_ttc) else None, collision=collision,
                predicted_conflict=level, closest=float(np.hypot(dx, dy).min()))


def ttc_at(t0: float, t: np.ndarray, clearance: np.ndarray, v_ego: np.ndarray,
           v_actor: np.ndarray) -> float | None:
    """TTC dọc tại `t0` = khoảng hở / tốc độ tiếp cận; None khi không tiếp cận."""
    gap = float(np.interp(t0, t, clearance))
    closing = float(np.interp(t0, t, v_ego)) - float(np.interp(t0, t, v_actor))
    return round(max(gap, 0.0) / closing, 4) if closing > CLOSING_MIN else None
