"""Shared pre-generation domain and concrete checks."""

import math

from .logical import GENERATOR_CFG
from .physics_check import PHYSICS_LIMITS
from .variants import allowed_range_for_observed


def validate_ranges(parameters, event_type: str | None = None):
    ranges = {}
    for item in parameters:
        lo, hi = item.get("range_min"), item.get("range_max")
        if isinstance(lo, bool) or isinstance(hi, bool) or lo is None or hi is None:
            raise ValueError(f"{item['key']}: Min/Max phải hữu hạn.")
        try:
            lo, hi = float(lo), float(hi)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{item['key']}: Min/Max phải là số.") from exc
        if not all(math.isfinite(v) for v in (lo, hi)):
            raise ValueError(f"{item['key']}: Min/Max phải hữu hạn.")
        if lo < 0 or lo > hi:
            raise ValueError(f"{item['key']}: cần 0 ≤ Min ≤ Max.")
        obs = item.get("observed")
        if obs is not None and not isinstance(obs, bool):
            try:
                obs_f = float(obs)
            except (TypeError, ValueError):
                obs_f = math.nan
            if math.isfinite(obs_f):
                allowed_lo, allowed_hi = allowed_range_for_observed(
                    event_type, item["key"], obs_f, str(item.get("unit") or ""),
                )
                if lo < allowed_lo - 1e-6 or hi > allowed_hi + 1e-6:
                    unit = f" {item['unit']}" if item.get("unit") else ""
                    raise ValueError(
                        f"{item['key']}: Min/Max ({lo}–{hi}{unit}) vượt khoảng bám log cho phép "
                        f"({allowed_lo}–{allowed_hi}{unit})."
                    )
        if item["key"] == "pedestrian_speed" and hi > PHYSICS_LIMITS["pedestrian"]["speed_max"]:
            raise ValueError("pedestrian_speed: miền tốc độ đi bộ vượt policy 3 m/s.")
        ranges[item["key"]] = (lo, hi)
    if {"speed_before", "speed_after", "brake_duration"} <= ranges.keys():
        before, after, duration = (ranges[key] for key in ("speed_before", "speed_after", "brake_duration"))
        if before[1] < after[0] or duration[1] <= 0:
            raise ValueError("speed_before: miền phanh không có tổ hợp hợp lệ.")
        if max(0, before[0] - after[1]) / duration[1] > PHYSICS_LIMITS["vehicle"]["decel_max"]:
            raise ValueError("brake_duration: miền phanh không có nghiệm trong giới hạn giảm tốc.")
    if "lane_change_duration" in ranges:
        maximum = ranges["lane_change_duration"][1]
        minimum = math.sqrt(GENERATOR_CFG["LANE_W"] * math.pi ** 2 /
                            (2 * PHYSICS_LIMITS["vehicle"]["friction_mu"] * PHYSICS_LIMITS["g"]))
        if maximum < minimum:
            raise ValueError("lane_change_duration: miền không có thời lượng đổi làn khả thi.")


def validate_concrete(logical, straight_template: bool = True):
    """V2. `straight_template` False: kịch bản gốc trên bản đồ AV2 (c2, R55) lấy vị trí ngang, tốc độ và đường đi từ
    log, không dùng mẫu đường thẳng, nên bỏ các phép kiểm chỉ của mẫu đó: gia tốc ngang của đổi làn hình sin, cửa sổ
    phủ hết lịch đổi làn (`lc_start` đo trong khung cố định của ego lúc t = 0, lệch khi ego đi đường cong) và trần
    3 m/s của tốc độ người đi bộ (người chạy trong log). Chuyển động thật được kiểm sau esmini theo R14a (cảnh báo)."""
    if logical.get("event_type") not in ("cut_in", "hard_braking", "pedestrian_crossing", "oncoming_intrusion", "cut_out"):
        raise ValueError("event_type: generator chưa hỗ trợ loại tình huống này.")
    for key in ("duration", "ego_v0", "actor_v0", "t_event", "lc_start", "lc_duration", "event_dur", "ped_v"):
        if key in logical:
            value = logical[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError(f"{key}: cần số hữu hạn không âm.")
    if logical.get("duration", 0) <= 0:
        raise ValueError("duration: thời lượng phải dương.")
    start = logical.get("lc_start", logical.get("t_event", 0))
    length = logical.get("lc_duration", logical.get("event_dur", 0))
    if straight_template and logical["event_type"] != "pedestrian_crossing" and start + length > logical["duration"] + 1e-9:
        raise ValueError("duration: cửa sổ không phủ hết hành động.")
    for key in ("actor_profile", "ego_profile", "obstacle_profile"):
        profile = logical.get(key, [])
        previous = -1.
        for time, speed in profile:
            if not all(math.isfinite(v) for v in (time, speed)) or time <= previous or speed < 0:
                raise ValueError(f"{key}: mốc thời gian phải tăng và tốc độ hữu hạn không âm.")
            if time > logical["duration"]:
                raise ValueError(f"{key}: mốc nằm ngoài cửa sổ mô phỏng.")
            previous = time
    if logical["event_type"] == "hard_braking":
        before, after, duration = (float(logical[k]) for k in ("brake_v_start", "brake_v_end", "event_dur"))
        if not all(math.isfinite(v) for v in (before, after, duration)):
            raise ValueError("Tham số phanh phải hữu hạn.")
        if after < 0 or before < after or duration <= 0:
            raise ValueError("Bộ giá trị phanh không hợp lệ.")
        if (before - after) / duration > PHYSICS_LIMITS["vehicle"]["decel_max"]:
            raise ValueError("Bộ giá trị phanh đòi giảm tốc vượt policy 8 m/s².")
    if logical["event_type"] == "pedestrian_crossing":
        cap = PHYSICS_LIMITS["pedestrian"]["speed_max"] if straight_template else math.inf
        if not 0 < float(logical["ped_v"]) <= cap:
            raise ValueError("pedestrian_speed: cần tốc độ trong (0, 3] m/s.")
    if logical["event_type"] == "oncoming_intrusion" and len(logical.get("actor_path") or []) < 2:
        raise ValueError("actor_path: thiếu quỹ đạo xe lấn làn.")
    if logical["event_type"] == "cut_out":
        if not logical.get("obstacle_profile") or logical.get("obstacle_gap0") is None:
            raise ValueError("obstacle: thiếu xe đứng/chậm phía trước.")
        if float(logical["obstacle_gap0"]) <= float(logical["gap0"]):
            raise ValueError("obstacle_gap: xe đứng/chậm phải ở xa hơn xe trước.")
    if logical["event_type"] in ("cut_in", "cut_out"):
        duration = float(logical["lc_duration"])
        if duration <= 0:
            raise ValueError("lc_duration: thời lượng đổi làn phải dương.")
        if not straight_template:
            return
        lateral_peak = GENERATOR_CFG["LANE_W"] * math.pi ** 2 / (2 * duration ** 2)
        if lateral_peak > PHYSICS_LIMITS["vehicle"]["friction_mu"] * PHYSICS_LIMITS["g"]:
            raise ValueError("lc_duration: profile sinusoidal đòi gia tốc ngang vượt giới hạn bám.")
