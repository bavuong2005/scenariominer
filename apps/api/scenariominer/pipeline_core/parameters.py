"""Ánh xạ bản ghi kịch bản logic → danh sách Parameter theo `docs/data_model.md` (mục Ánh xạ khóa).

Chỉ điền khóa tính được từ log. Ego minh họa và giá trị mặc định không được ghi như số đo (R26, R26a).
"""
import math

import numpy as np

from .logical import GENERATOR_CFG
from .variants import allowed_range_for_observed, parameter_bounds

# (key, label, unit, logical key | callable, value_source, cần ego từ log)
_SPECS = {
    "cut_in": [
        ("start_time", "Thời điểm bắt đầu đổi làn", "s", "lc_start", "computed", False),
        ("lane_change_duration", "Thời gian đổi làn", "s", "lc_duration", "computed", False),
        ("initial_gap", "Khoảng cách dọc ban đầu", "m", "gap0", "computed", True),
        ("ego_speed", "Tốc độ ego", "m/s", "ego_v0", "observed", True),
        ("actor_speed", "Tốc độ xe chen", "m/s", "actor_v0", "observed", False),   # R45
        ("min_distance", "Khoảng cách nhỏ nhất", "m", "min_distance", "computed", True),
    ],
    "hard_braking": [
        ("start_time", "Thời điểm bắt đầu phanh", "s", "t_event", "computed", False),
        ("speed_before", "Tốc độ trước phanh", "m/s", "brake_v_start", "observed", False),
        ("speed_after", "Tốc độ sau phanh", "m/s", "brake_v_end", "observed", False),
        ("deceleration", "Gia tốc chậm dần trung bình", "m/s²", "brake_decel", "computed", False),
        ("brake_duration", "Thời gian phanh", "s", "event_dur", "computed", False),
        ("ego_speed", "Tốc độ ego (xe phía sau)", "m/s", "ego_v0", "observed", True),   # R45
        ("initial_gap", "Khoảng cách dọc ban đầu", "m", "gap0", "computed", True),       # R45
    ],
    "pedestrian_crossing": [
        ("start_time", "Thời điểm bắt đầu băng qua", "s", "t_event", "computed", False),
        ("ego_speed", "Tốc độ ego", "m/s", "ego_v0", "observed", True),
        ("pedestrian_speed", "Tốc độ người đi bộ", "m/s", "ped_v", "observed", False),
        ("initial_distance", "Khoảng cách dọc ban đầu", "m", "gap0", "computed", True),
        ("crossing_duration", "Thời gian băng qua", "s", "event_dur", "computed", False),
        ("min_distance", "Khoảng cách nhỏ nhất", "m", "min_distance", "computed", True),
        ("time_to_closest", "Thời điểm gần nhất", "s", "time_to_closest", "computed", True),
    ],
    "oncoming_intrusion": [   # R57
        ("start_time", "Thời điểm bắt đầu lấn làn", "s", "t_event", "computed", False),
        ("intrusion_duration", "Thời gian ở làn ngược chiều", "s", "event_dur", "computed", False),
        ("intrusion_depth", "Độ sâu lấn làn", "m", "intrusion_depth", "computed", False),
        ("initial_gap", "Khoảng cách dọc ban đầu", "m", "gap0", "computed", True),
        ("ego_speed", "Tốc độ ego", "m/s", "ego_v0", "observed", True),
        ("actor_speed", "Tốc độ xe lấn làn", "m/s", "actor_v0", "observed", False),
        ("min_distance", "Khoảng cách nhỏ nhất", "m", "min_distance", "computed", True),
    ],
    "cut_out": [   # R58
        ("start_time", "Thời điểm xe trước tách làn", "s", "lc_start", "computed", False),
        ("lane_change_duration", "Thời gian tách làn", "s", "lc_duration", "computed", False),
        ("initial_gap", "Khoảng cách tới xe trước", "m", "gap0", "computed", True),
        ("obstacle_gap", "Khoảng cách tới xe đứng/chậm", "m", "obstacle_gap0", "computed", True),
        ("ego_speed", "Tốc độ ego", "m/s", "ego_v0", "observed", True),
        ("actor_speed", "Tốc độ xe tách làn", "m/s", "actor_v0", "observed", False),
        ("obstacle_speed", "Tốc độ xe đứng/chậm", "m/s", "obstacle_v0", "observed", False),
    ],
}

# Khóa mà generator cần để sinh .xosc; thiếu thì không sinh (R26).
REQUIRED_FOR_XOSC = {"cut_in": ("lane_change_duration", "start_time"),
                     "cut_out": ("lane_change_duration", "start_time")}


def _closest(p):
    rel = np.asarray(p["log_rel"], float)
    if rel.size == 0:
        return None, None
    d = np.linalg.norm(rel, axis=1)
    i = int(d.argmin())
    return float(d[i]), float(p["log_t"][i])


def _finite(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


# R63: giá trị log bằng 0 thì ±20 % cho khoảng 0–0 không chỉnh được; dùng cửa sổ tuyệt đối theo đơn vị.
ZERO_SPAN = {"s": 1.0, "m": 2.0, "m/s": 1.0, "m/s²": 1.0, "m/s^2": 1.0}


def suggested_range(value: float, cfg=GENERATOR_CFG, unit: str = "") -> tuple[float, float]:
    if value == 0 and unit in ZERO_SPAN:
        return 0.0, ZERO_SPAN[unit]
    lo, hi = value * min(cfg["SWEEP"]), value * max(cfg["SWEEP"])
    return round(min(lo, hi), 3), round(max(lo, hi), 3)


def _policy_range(event_type: str, key: str, lo: float, hi: float, allowed_hi: float) -> tuple[float, float]:
    """Khoảng đề xuất không nằm hẳn dưới cận dưới policy của biến thể (`variant_bounds.json`).

    Log có giá trị ngoài miền của mẫu đường thẳng: xe chen bắt đầu ngang/sau ego (`initial_gap` âm, policy ≥ 5 m), ego
    gần đứng yên, xe tách/đổi làn trong 1 s vì chỉ dịch ngang một phần làn (`lane_change_duration`, policy ≥ 1,5 s: đổi
    làn hình sin 3,5 m trong giới hạn bám). Giữ ±20 % quanh giá trị đo thì khoảng vô nghiệm (V1 chặn sinh `.xosc` dù
    kịch bản gốc c2 lấy chuyển động từ log) hoặc mọi biến thể đều `OUT_OF_RANGE`. Khi đó Min = cận dưới policy,
    Max = max(Max cũ; Min × 1,2), trong khoảng bám log V1; `observed` giữ giá trị đo. `lane_change_duration` nâng cả
    khi chỉ Min dưới cận (mọi giá trị dưới 1,5 s đều vô nghiệm với mẫu)."""
    policy = parameter_bounds(event_type, key)
    if policy is None or policy[0] > allowed_hi:
        return lo, hi
    below = lo < policy[0] if key == "lane_change_duration" else hi < policy[0]
    if not below:
        return lo, hi
    lo = policy[0]
    return lo, round(min(max(hi, lo * 1.2), allowed_hi, policy[1]), 3)


def build_parameters(p: dict, cfg=GENERATOR_CFG) -> list[dict]:
    values = dict(p)
    values["min_distance"], values["time_to_closest"] = _closest(p)
    if p.get("lc_duration_defaulted"):
        values["lc_start"] = values["lc_duration"] = None
    out = []
    for key, label, unit, src, value_source, needs_log_ego in _SPECS[p["event_type"]]:
        if needs_log_ego and p.get("ego_synthetic"):
            continue
        v = values.get(src)
        if not _finite(v):
            continue
        v = round(float(v), 3)
        lo, hi = suggested_range(v, cfg, unit)
        allowed_lo, allowed_hi = allowed_range_for_observed(p["event_type"], key, v, unit)
        lo = round(max(lo, allowed_lo), 3)
        hi = round(min(hi, allowed_hi), 3)
        lo, hi = _policy_range(p["event_type"], key, lo, hi, allowed_hi)
        if lo > hi:
            lo = hi
        out.append(dict(key=key, label=label, unit=unit, observed=v, range_min=lo, range_max=hi,
                        range_source="suggested", value_source=value_source))
    return out


def missing_for_xosc(event_type: str, parameters: list[dict]) -> list[str]:
    have = {x["key"] for x in parameters}
    return [k for k in REQUIRED_FOR_XOSC.get(event_type, ()) if k not in have]
