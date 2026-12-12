"""Apply concrete UI parameter values to a copied logical scenario."""

import json
import math
import random
from pathlib import Path

BOUNDS_PATH = Path(__file__).with_name("variant_bounds.json")


def _storage_bounds_path() -> Path | None:
    import os

    root = os.getenv("SCENARIOMINER_STORAGE_ROOT")
    return Path(root) / "policy" / "variant_bounds.json" if root else None


def load_variant_bounds(path: Path | None = None) -> dict:
    if path is not None:
        return json.loads(path.read_text(encoding="utf-8"))
    override = _storage_bounds_path()
    if override is not None and override.is_file():
        return json.loads(override.read_text(encoding="utf-8"))
    return json.loads(BOUNDS_PATH.read_text(encoding="utf-8"))


def update_variant_bounds(event_type: str, updates: dict[str, tuple[float, float]], path: Path | None = None) -> dict:
    """Persist engineer-edited Min/Max bounds into variant_bounds.json."""
    bounds = load_variant_bounds(path)
    params = (bounds.get(event_type) or {}).get("parameters")
    if not isinstance(params, dict):
        return bounds
    changed = False
    for key, (lo, hi) in updates.items():
        if key not in params:
            continue
        lo_f, hi_f = float(lo), float(hi)
        if not (math.isfinite(lo_f) and math.isfinite(hi_f)) or lo_f < 0 or lo_f > hi_f:
            raise ValueError(f"{key}: cần 0 ≤ Min ≤ Max hữu hạn.")
        params[key]["min"] = round(lo_f, 3)
        params[key]["max"] = round(hi_f, 3)
        changed = True
    if not changed:
        return bounds
    payload = json.dumps(bounds, ensure_ascii=False, indent=2) + "\n"
    targets = [path] if path is not None else [BOUNDS_PATH, _storage_bounds_path()]
    for target in targets:
        if target is None:
            continue
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(".json.tmp")
            tmp.write_text(payload, encoding="utf-8")
            tmp.replace(target)
        except OSError:
            if path is not None:
                raise
    return bounds


VARIANT_BOUNDS = load_variant_bounds()

# Public parameter key -> logical input consumed by the OpenSCENARIO generator.
_FIELDS = {
    "cut_in": {
        "start_time": "lc_start",
        "lane_change_duration": "lc_duration",
        "initial_gap": "gap0",
        "ego_speed": "ego_v0",
        "actor_speed": "actor_v0",          # R45
    },
    "hard_braking": {
        "start_time": "t_event",
        "speed_before": "brake_v_start",
        "speed_after": "brake_v_end",
        "brake_duration": "event_dur",
        "ego_speed": "ego_v0",              # R45, chỉ khi ego từ log
        "initial_gap": "gap0",              # R45, chỉ khi ego từ log
    },
    "pedestrian_crossing": {
        "start_time": "t_event",
        "ego_speed": "ego_v0",
        "pedestrian_speed": "ped_v",
        "initial_distance": "gap0",
        "crossing_duration": "event_dur",
    },
    "oncoming_intrusion": {             # R57: quỹ đạo theo log; khoảng cách dời cả actor_path
        "initial_gap": "gap0",
        "ego_speed": "ego_v0",
        "actor_speed": "actor_v0",
    },
    "cut_out": {                        # R58
        "start_time": "lc_start",
        "lane_change_duration": "lc_duration",
        "initial_gap": "gap0",
        "obstacle_gap": "obstacle_gap0",
        "ego_speed": "ego_v0",
        "actor_speed": "actor_v0",
    },
}


def editable_parameter_keys(event_type: str) -> set[str]:
    return set(_FIELDS.get(event_type, {}))


def parameter_bounds(event_type: str, key: str, bounds: dict | None = None) -> tuple[float, float] | None:
    active = load_variant_bounds() if bounds is None else bounds
    spec = (active.get(event_type) or {}).get("parameters", {}).get(key)
    if not spec:
        return None
    return float(spec["min"]), float(spec["max"])


def allowed_range_for_observed(
    event_type: str | None,
    key: str,
    observed: float,
    unit: str = "",
    bounds: dict | None = None,
) -> tuple[float, float]:
    """V1 envelope anchored to the observed log value (e.g. [0x, 2x] with min_span for ~0)."""
    active = load_variant_bounds() if bounds is None else bounds
    rel = active.get("relative_policy") or {}
    min_factor = float(rel.get("min_factor", 0.0))
    max_factor = float(rel.get("max_factor", 2.0))
    spans = rel.get("min_span_by_unit") or {}
    obs = max(0.0, float(observed))
    lo = max(0.0, obs * min_factor)
    min_span = float(spans.get(unit, 0.0))
    hi = max(obs * max_factor, obs + min_span)
    if event_type:
        policy = parameter_bounds(event_type, key, active)
        if policy is not None:
            hi = min(hi, policy[1])
    return round(lo, 3), round(max(lo, hi), 3)


def validate_variant_bounds(event_type: str, values: dict[str, float], bounds: dict | None = None) -> None:
    active = load_variant_bounds() if bounds is None else bounds
    policy = active.get(event_type) or {}
    params = policy.get("parameters") or {}
    for key, raw in values.items():
        number = float(raw)
        if not math.isfinite(number):
            raise ValueError("Giá trị tham số phải là số hữu hạn.")
        spec = params.get(key)
        if spec is not None and not (float(spec["min"]) <= number <= float(spec["max"])):
            unit = f" {spec['unit']}" if spec.get("unit") else ""
            raise ValueError(f"{key}: giá trị phải nằm trong khoảng {spec['min']}–{spec['max']}{unit}.")
    constraints = policy.get("constraints") or {}
    if event_type in ("cut_in", "cut_out"):
        max_end = constraints.get("max_action_end_s")
        if max_end is not None and "start_time" in values and "lane_change_duration" in values:
            if float(values["start_time"]) + float(values["lane_change_duration"]) > float(max_end):
                raise ValueError(f"Tổng thời điểm bắt đầu và thời gian đổi làn không vượt quá {max_end} s.")
        beyond = constraints.get("min_obstacle_beyond_actor_m")
        if event_type == "cut_out" and beyond is not None and "initial_gap" in values and "obstacle_gap" in values:
            if float(values["obstacle_gap"]) < float(values["initial_gap"]) + float(beyond):
                raise ValueError(f"Xe đứng/chậm phải ở xa hơn xe trước ít nhất {beyond} m.")
    elif event_type == "hard_braking":
        if "speed_before" in values and "speed_after" in values:
            drop = float(values["speed_before"]) - float(values["speed_after"])
            min_drop = float(constraints.get("min_speed_drop_mps", 0.0))
            if drop < min_drop:
                raise ValueError(f"Phanh gấp cần giảm tốc ít nhất {min_drop} m/s (tốc độ trước > sau phanh).")
    elif event_type == "pedestrian_crossing":
        min_dist = constraints.get("min_crossing_distance_m")
        if min_dist is not None and "pedestrian_speed" in values and "crossing_duration" in values:
            if float(values["pedestrian_speed"]) * float(values["crossing_duration"]) < float(min_dist):
                raise ValueError(f"Quãng đường băng qua (tốc độ × thời gian) cần tối thiểu {min_dist} m.")
        max_end = constraints.get("max_action_end_s")
        if max_end is not None and "start_time" in values and "crossing_duration" in values:
            if float(values["start_time"]) + float(values["crossing_duration"]) > float(max_end):
                raise ValueError(f"Tổng thời điểm bắt đầu và thời gian băng qua không vượt quá {max_end} s.")


SPEED_SOURCE_MIN = 0.5   # m/s: tốc độ log dưới mức này không nhân hệ số được (R45)


def _scale(updated: dict, field: str, scale_field: str, value: float, label: str) -> None:
    source = float(updated.get(field) or 0.0)
    if source < SPEED_SOURCE_MIN:
        raise ValueError(f"{label} trong log quá nhỏ để nhân hệ số.")
    if value < 0:
        raise ValueError(f"{label} không được âm.")
    updated[scale_field] = value / source


def apply_parameter_values(logical: dict, values: dict[str, float]) -> dict:
    """Return a modified copy; never mutate the source scenario's logical data."""
    event_type = logical.get("event_type")
    fields = _FIELDS.get(event_type)
    if fields is None:
        raise ValueError("Loại tình huống này chưa hỗ trợ tạo biến thể.")
    unknown = set(values) - set(fields)
    if unknown:
        raise ValueError("Có tham số chỉ dùng để đo kết quả, không thể nhập làm đầu vào kịch bản.")
    validate_variant_bounds(event_type, values)
    updated = dict(logical)
    for key, value in values.items():
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Giá trị tham số phải là số hữu hạn.")
        # R45: tốc độ đầu đổi thì cả đường tốc độ nhân cùng hệ số, Init không nhảy bậc.
        if key == "ego_speed":
            original_speed = float(updated.get("ego_v0") or 0.0)
            updated["ego_scale"] = number / original_speed if original_speed > 0 else 0.0
        elif key == "actor_speed":
            _scale(updated, "actor_v0", "actor_scale", number,
                   {"cut_in": "Tốc độ xe chen", "cut_out": "Tốc độ xe tách làn"}.get(event_type, "Tốc độ xe lấn làn"))
        elif key == "pedestrian_speed":
            # generator nhân actor_scale vào cả Init và actor_profile của người đi bộ (R41)
            _scale(updated, "ped_v", "actor_scale", number, "Tốc độ người đi bộ")
        elif key in ("initial_distance", "initial_gap") and updated.get("actor_path"):
            shift = number - float(updated["gap0"])   # dời cả đường đi của người đi bộ, giữ hình dạng
            updated["actor_path"] = [[pt[0], pt[1] + shift, pt[2]] for pt in updated["actor_path"]]
        updated[fields[key]] = number

    if event_type == "hard_braking":
        before = updated["brake_v_start"]
        after = updated["brake_v_end"]
        duration = updated["event_dur"]
        if before < 0 or after < 0 or after > before or duration <= 0:
            raise ValueError("Phanh gấp cần tốc độ sau phanh không lớn hơn tốc độ trước phanh và thời gian dương.")
        # Keep the displayed after-braking speed consistent with the braking
        # profile used by the XOSC generator.
        updated["brake_decel"] = (before - after) / duration
        updated["actor_v1"] = after
    elif event_type == "pedestrian_crossing":
        if updated["ped_v"] <= 0:
            raise ValueError("Tốc độ người đi bộ phải lớn hơn 0 để tạo chuyển động băng qua.")
        updated["crossing_distance"] = updated["ped_v"] * updated["event_dur"]

    for key in ("lc_duration", "event_dur"):
        if key in updated and updated[key] <= 0:
            raise ValueError("Thời lượng phải lớn hơn 0.")
    for key in ("ego_v0", "ped_v", "brake_v_start", "brake_v_end", "gap0"):
        if key in updated and updated[key] < 0:
            raise ValueError("Tốc độ và khoảng cách không được âm.")
    if (("lc_start" in updated and updated["lc_start"] < 0)
            or ("t_event" in updated and updated["t_event"] < 0)):
        raise ValueError("Thời điểm bắt đầu không được âm.")

    event_start = updated.get("lc_start", updated.get("t_event", 0.0))
    event_length = updated.get("lc_duration", updated.get("event_dur", 0.0))
    updated["duration"] = max(float(updated["duration"]), event_start + event_length + 0.5)
    from .validators import validate_concrete

    validate_concrete(updated)
    return updated


def sample_concrete_variants(
    logical: dict,
    parameters: list[dict],
    count: int = 8,
    seed: int = 24,
) -> dict:
    """Sample `count` concrete parameter sets inside Min–Max (LHS) and filter with V2."""
    event_type = logical.get("event_type") or ""
    editable = editable_parameter_keys(event_type)
    by_key = {p["key"]: p for p in parameters if p.get("key") in editable}
    if not by_key:
        raise ValueError("Kịch bản này không có tham số đầu vào để lấy mẫu biến thể.")
    if count < 1 or count > 10:
        raise ValueError("Số lượng concrete cần nằm trong khoảng 1–10.")

    rng = random.Random(seed)
    keys = sorted(by_key)
    strata_by_key: dict[str, list[float]] = {}
    for key in keys:
        lo = float(by_key[key]["range_min"])
        hi = float(by_key[key]["range_max"])
        if lo > hi:
            raise ValueError(f"{key}: Min phải nhỏ hơn hoặc bằng Max.")
        samples = [
            round(lo + (hi - lo) * ((i + rng.random()) / count), 3) if hi > lo else round(lo, 3)
            for i in range(count)
        ]
        rng.shuffle(samples)
        strata_by_key[key] = samples

    accepted: list[dict] = []
    rejected: list[dict] = []
    for idx in range(count):
        values = {key: strata_by_key[key][idx] for key in keys}
        try:
            apply_parameter_values(logical, values)
            accepted.append({"values": values})
        except ValueError as exc:
            rejected.append({"values": values, "reason": str(exc)})
    return {"requested": count, "accepted": accepted, "rejected": rejected}
