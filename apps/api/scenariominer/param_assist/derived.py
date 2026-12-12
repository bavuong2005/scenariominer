"""Đại lượng dẫn xuất, tính khả thi và giải ngược (R46) cho cut-in, hard braking, người đi bộ.

Cách áp giá trị đầu vào theo R45. Mô hình nhanh ở `cut_in`, `hard_braking`, `pedestrian`; module này
điều phối: kiểm Min/Max, áp giá trị (gồm V2), chạy mô hình, kiểm gia tốc profile, lọc theo ràng
buộc và lấy lưới để giải ngược. Đây là ước tính; kiểm chứng vẫn là esmini.
"""
from __future__ import annotations

import itertools
import math
from collections import Counter
from collections.abc import Iterable, Mapping

import numpy as np

from ..pipeline_core.logical import GENERATOR_CFG
from ..pipeline_core.physics_check import PHYSICS_LIMITS
from ..pipeline_core.variants import apply_parameter_values
from . import cut_in, hard_braking, pedestrian

MODEL_VERSION = "1.0.0"
SPECS = {m.EVENT_TYPE: m for m in (cut_in, hard_braking, pedestrian)}
EVENT_TYPES = tuple(SPECS)

COMMON_DERIVED = ("min_ttc",)
TTC_LIKE = frozenset({"min_ttc", "ttc_at_lc_start", "ttc_at_brake_start", "ttc_at_entry"})
COMMON_UNITS = {"min_ttc": "s"}
COMMON_LABELS = {"min_ttc": "TTC nhỏ nhất trên cả cửa sổ (như simulate.min_ttc); null là không tiếp cận"}
COMMON_REJECTIONS = ("OUT_OF_RANGE", "CONCRETE_INVALID", "PROFILE_ACCEL_EXCEEDED")
CONSTRAINT_CODE = "CONSTRAINT"

GRID_BUDGET = 4096
LEVELS_MIN, LEVELS_MAX = 3, 9
BOX_TARGET = 0.8         # hộp thu hẹp (thông tin phụ): ít nhất 80 % bộ trong hộp đạt, nếu thu hẹp được tới đó
BATCH_SIZE = 10          # N: tối đa 10 Concrete Scenario mỗi lần bấm sinh lô (5 nấc × 2); nhóm chốt 2026-12-02
PREVIEW_SAMPLES = 2000   # ứng viên rải khi xem trước lô
MAX_CANDIDATES = 4000    # trần ứng viên rải cho một lô
BINS = 5                 # số nấc của đại lượng mục tiêu khi chọn đều
_TOL = 1e-9
_RANGE_TOL = 1e-6        # lưới làm tròn 6 chữ số; điểm ở mép khoảng không bị coi là ngoài miền
_HEAVY_FIELDS = ("log_rel", "log_t")   # không cần cho mô hình; bỏ khi sao chép để lấy mẫu nhanh


def spec_for(logical_or_type):
    event_type = logical_or_type if isinstance(logical_or_type, str) else logical_or_type.get("event_type")
    spec = SPECS.get(event_type)
    if spec is None:
        raise ValueError(f"Loại tình huống chưa hỗ trợ: {event_type!r}.")
    return spec


def _finite(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def input_keys(logical: Mapping) -> tuple[str, ...]:
    """Khóa đầu vào dùng được cho bản ghi này: có giá trị đo, ego minh họa thì bỏ khóa ego (R26a)."""
    spec = spec_for(logical)
    keys = []
    for key, field in spec.INPUTS.items():
        if key in spec.EGO_INPUTS and logical.get("ego_synthetic"):
            continue
        if _finite(logical.get(field)):
            keys.append(key)
    return tuple(keys)


def derived_keys(event_type: str) -> tuple[str, ...]:
    """Đại lượng dẫn xuất dùng được trong ràng buộc."""
    return spec_for(event_type).DERIVED + COMMON_DERIVED


def quantities(logical: Mapping) -> tuple[str, ...]:
    return input_keys(logical) + derived_keys(logical["event_type"])


def units(event_type: str) -> dict[str, str]:
    return {**spec_for(event_type).UNITS, **COMMON_UNITS}


def labels(event_type: str) -> dict[str, str]:
    return {**spec_for(event_type).LABELS, **COMMON_LABELS}


def rejection_codes(event_type: str) -> tuple[str, ...]:
    return COMMON_REJECTIONS + spec_for(event_type).REJECTIONS


def observed_values(logical: Mapping) -> dict[str, float]:
    """Giá trị đo của các tham số đầu vào dùng được."""
    fields = spec_for(logical).INPUTS
    return {key: float(logical[fields[key]]) for key in input_keys(logical)}


def ranges_from_parameters(parameters: Iterable[Mapping], logical: Mapping) -> dict[str, tuple[float, float]]:
    """Min/Max đã lưu của các tham số đầu vào, từ danh sách `Parameter` của Scenario."""
    allowed = set(input_keys(logical))
    return {p["key"]: (float(p["range_min"]), float(p["range_max"]))
            for p in parameters if p.get("key") in allowed}


def apply_values(logical: Mapping, values: Mapping[str, float]) -> dict:
    """Bản sao bản ghi logic đã áp giá trị theo R45. Không sửa bản gốc. Lỗi giá trị nâng `ValueError`.

    Cách áp nằm ở `variants.apply_parameter_values` (dùng chung với biến thể đơn lẻ và lô), hàm đó
    cũng chạy policy `variant_bounds.json` và V2 (`validate_concrete`). Ở đây chỉ chặn khóa không phải
    đầu vào dùng được của bản ghi (ego minh họa, khóa người đi bộ không đổi `.xosc`).
    """
    spec = spec_for(logical)
    unknown = set(values) - set(input_keys(logical))
    if unknown:
        raise ValueError(f"Khóa không phải tham số đầu vào dùng được của {spec.EVENT_TYPE}: {sorted(unknown)}.")
    base = {k: v for k, v in logical.items() if k not in _HEAVY_FIELDS}
    return apply_parameter_values(base, {k: float(v) for k, v in values.items()})


def _empty_result(logical: Mapping, resolved: Mapping) -> dict:
    spec = spec_for(logical)
    result = dict(model_version=MODEL_VERSION, event_type=spec.EVENT_TYPE,
                  ego_synthetic=bool(logical.get("ego_synthetic")), values=dict(resolved))
    for key in spec.DERIVED + spec.INFO_ONLY + COMMON_DERIVED:
        result[key] = None
    result.update(collision=None, predicted_conflict=None, feasible=False, rejections=[])
    return result


def evaluate(logical: Mapping, values: Mapping[str, float] | None = None,
             ranges: Mapping[str, tuple[float, float]] | None = None) -> dict:
    """Đại lượng dẫn xuất và tính khả thi (R46) của một bộ giá trị.

    `values`: tham số đầu vào cần đổi, khóa vắng giữ giá trị đo. `ranges`: miền đang xét
    (Min/Max đã lưu hoặc miền tìm); bỏ trống thì không kiểm `OUT_OF_RANGE`.
    """
    spec = spec_for(logical)
    values = dict(values or {})
    resolved = {**observed_values(logical), **{k: float(v) for k, v in values.items()}}
    result = _empty_result(logical, resolved)
    rejections = result["rejections"]
    if ranges:
        for key, value in resolved.items():
            bounds = ranges.get(key)
            if bounds and not bounds[0] - _RANGE_TOL <= value <= bounds[1] + _RANGE_TOL:
                rejections.append("OUT_OF_RANGE")
                break
    try:
        q = apply_values(logical, values)
    except (KeyError, TypeError, ValueError):
        rejections.append("CONCRETE_INVALID")
        return result

    derived, own, slopes = spec.model(q, logical)
    result.update(derived)
    rejections.extend(own)
    for kind, accel, decel in slopes:
        limits = PHYSICS_LIMITS[kind]
        if accel > limits["accel_max"] + 1e-6 or decel > limits.get("decel_max", limits["accel_max"]) + 1e-6:
            rejections.append("PROFILE_ACCEL_EXCEEDED")
            break
    result["feasible"] = not rejections
    return result


def validate_constraints(constraints: Iterable[Mapping], allowed: Iterable[str]) -> list[str]:
    """Lỗi schema của danh sách `Constraint`; rỗng là hợp lệ. `allowed`: `quantities(logical)`."""
    allowed = set(allowed)
    errors = []
    for i, c in enumerate(constraints):
        if not isinstance(c, Mapping):
            errors.append(f"[{i}] ràng buộc phải là object.")
            continue
        quantity = c.get("quantity")
        if quantity not in allowed:
            errors.append(f"[{i}] đại lượng không được phép: {quantity!r}.")
            continue
        bounds = [c.get("min"), c.get("max")]
        if all(b is None for b in bounds):
            errors.append(f"[{i}] {quantity}: cần ít nhất một cận.")
            continue
        if any(b is not None and not _finite(b) for b in bounds):
            errors.append(f"[{i}] {quantity}: cận phải là số hữu hạn.")
            continue
        if None not in bounds and bounds[0] > bounds[1]:
            errors.append(f"[{i}] {quantity}: min lớn hơn max.")
    return errors


def satisfies(result: Mapping, constraints: Iterable[Mapping]) -> bool:
    """Bộ giá trị đã `evaluate` có thỏa mọi ràng buộc không.

    Đại lượng TTC null nghĩa là vô cùng: chỉ thỏa ràng buộc không có cận trên.
    """
    for c in constraints:
        quantity = c["quantity"]
        value = result["values"].get(quantity) if quantity in result["values"] else result.get(quantity)
        lo, hi = c.get("min"), c.get("max")
        if value is None:
            if quantity in TTC_LIKE and hi is None:
                continue
            return False
        if (lo is not None and value < lo - _TOL) or (hi is not None and value > hi + _TOL):
            return False
    return True


def relaxable_codes(event_type: str) -> tuple[str, ...]:
    """Mã điều kiện đúng chuẩn (R46) được bỏ theo yêu cầu; điều kiện cứng không nằm ở đây."""
    return tuple(spec_for(event_type).RELAXABLE)


def validate_relax(relax: Iterable, event_type: str) -> list[str]:
    allowed = set(relaxable_codes(event_type))
    return [f"relax: mã không được bỏ cho {event_type}: {code!r}." for code in relax if code not in allowed]


def _screen(logical, candidates, constraints, ranges, relax=()):
    """[(values, result, mã loại hoặc None)] cho từng ứng viên; mã trong `relax` không chặn."""
    constraints, relax = list(constraints), set(relax)
    out = []
    for values in candidates:
        result = evaluate(logical, values, ranges)
        blocking = [code for code in result["rejections"] if code not in relax]
        if blocking:
            code = blocking[0]
        elif constraints and not satisfies(result, constraints):
            code = CONSTRAINT_CODE
        else:
            code = None
        out.append((values, result, code))
    return out


def classify(logical: Mapping, candidates: Iterable[Mapping[str, float]], constraints: Iterable[Mapping] = (),
             ranges: Mapping[str, tuple[float, float]] | None = None, relax: Iterable[str] = ()) -> list[str | None]:
    """Mỗi ứng viên: None nếu đạt (điều kiện còn áp + ràng buộc), ngược lại mã loại đầu tiên."""
    return [code for *_, code in _screen(logical, candidates, constraints, ranges, relax)]


def filter_candidates(logical: Mapping, candidates: Iterable[Mapping[str, float]],
                      constraints: Iterable[Mapping] = (),
                      ranges: Mapping[str, tuple[float, float]] | None = None,
                      relax: Iterable[str] = ()) -> tuple[list[dict[str, float]], dict[str, int]]:
    """Giữ bộ đạt điều kiện còn áp và ràng buộc. Trả (bộ được giữ, số bị loại theo lý do đầu tiên).

    Hàm cho phần sinh lô gọi trước V2 khi engineer áp ràng buộc (R46). `relax`: mã điều kiện đúng
    chuẩn được bỏ cho yêu cầu này.
    """
    candidates = list(candidates)
    codes = classify(logical, candidates, constraints, ranges, relax)
    kept = [dict(v) for v, code in zip(candidates, codes) if code is None]
    return kept, dict(Counter(code for code in codes if code is not None))


def auto_levels(n_varied: int) -> int:
    """Số mức mỗi tham số để lưới không quá `GRID_BUDGET` bộ, trong [3, 9]."""
    if n_varied <= 0:
        return 1
    return max(LEVELS_MIN, min(LEVELS_MAX, int(math.floor(GRID_BUDGET ** (1 / n_varied) + 1e-9))))


def grid(ranges: Mapping[str, tuple[float, float]], levels: int | None = None) -> list[dict[str, float]]:
    """Lưới đều trong miền; tham số có Min = Max chỉ một mức. `levels` None thì tự chọn."""
    keys = list(ranges)
    varied = sum(1 for k in keys if ranges[k][1] - ranges[k][0] > _TOL)
    levels = levels or auto_levels(varied)
    axes = [np.linspace(lo, hi, levels) if hi - lo > _TOL else np.array([lo])
            for lo, hi in (ranges[k] for k in keys)]
    return [dict(zip(keys, (round(float(v), 6) for v in combo))) for combo in itertools.product(*axes)]


def shrink_box(axes: list[np.ndarray], ok: np.ndarray, target: float = BOX_TARGET) -> tuple[list[tuple[int, int]], float]:
    """Thu hẹp hộp tham lam trên lưới: mỗi bước bỏ một mức ở mép một trục sao cho tỉ lệ bộ đạt
    trong hộp tăng nhiều nhất (hòa thì giữ nhiều bộ đạt hơn). Dừng khi tỉ lệ ≥ `target` hoặc không tăng.

    `ok`: mảng bool có hình dạng (số mức trục 1, số mức trục 2, ...). Trả (chỉ số [lo, hi] mỗi trục, tỉ lệ).
    """
    box = [(0, len(a) - 1) for a in axes]

    def stats(b):
        sub = ok[tuple(slice(lo, hi + 1) for lo, hi in b)]
        return (float(sub.mean()) if sub.size else 0.0), int(sub.sum())

    current, _ = stats(box)
    while current < target - 1e-12:
        best = None
        for axis, (lo, hi) in enumerate(box):
            if hi <= lo:
                continue
            for cand in ((lo + 1, hi), (lo, hi - 1)):
                b = box[:axis] + [cand] + box[axis + 1:]
                ratio, count = stats(b)
                if count and (best is None or (ratio, count) > best[:2]):
                    best = (ratio, count, b)
        if best is None or best[0] <= current + 1e-12:
            break
        current, box = best[0], best[2]
    return box, current


def check_feasibility(logical: Mapping, ranges: Mapping[str, tuple[float, float]],
                      constraints: Iterable[Mapping] = (), levels: int | None = None,
                      relax: Iterable[str] = ()) -> dict:
    """Giải ngược: lấy lưới đều trong miền, đếm bộ khả thi và thỏa ràng buộc.

    `bounds`: khoảng bao các bộ đạt (mỗi mức có ít nhất một tổ hợp đạt). `suggested`: hộp thu hẹp
    tham lam để phần lớn bộ bên trong đạt (`suggested_yield`), dùng làm Min/Max đề xuất (R46).
    """
    ranges = {k: (float(lo), float(hi)) for k, (lo, hi) in ranges.items()}
    keys = list(ranges)
    varied = sum(1 for lo, hi in ranges.values() if hi - lo > _TOL)
    levels = levels or auto_levels(varied)
    axes = [np.round(np.linspace(lo, hi, levels), 6) if hi - lo > _TOL else np.array([lo])
            for lo, hi in ranges.values()]
    candidates = grid(ranges, levels)
    codes = classify(logical, candidates, constraints, ranges, relax)
    kept = [v for v, code in zip(candidates, codes) if code is None]
    result = dict(model_version=MODEL_VERSION, levels=levels, total=len(candidates), feasible_count=len(kept),
                  rejected_by_reason=dict(Counter(c for c in codes if c is not None)), bounds={},
                  suggested={}, suggested_yield=0.0, suggested_count=0,
                  ranges={k: list(v) for k, v in ranges.items()})
    if not kept:
        return result
    result["bounds"] = {k: [min(v[k] for v in kept), max(v[k] for v in kept)] for k in keys}
    ok = np.array([c is None for c in codes]).reshape([len(a) for a in axes])
    box, ratio = shrink_box(axes, ok)
    result["suggested"] = {k: [float(a[lo]), float(a[hi])] for k, a, (lo, hi) in zip(keys, axes, box)}
    result["suggested_yield"] = round(ratio, 4)
    result["suggested_count"] = int(ok[tuple(slice(lo, hi + 1) for lo, hi in box)].sum())
    return result


# ------------------------------------------------------------------ cách A: lọc ứng viên của lô

def sample_candidates(ranges: Mapping[str, tuple[float, float]], n: int, rng) -> list[dict[str, float]]:
    """`n` bộ rải ngẫu nhiên đều trong miền; tham số có Min = Max giữ một giá trị."""
    return [{k: round(lo if hi - lo <= _TOL else rng.uniform(lo, hi), 6) for k, (lo, hi) in ranges.items()}
            for _ in range(n)]


def target_quantity(constraints: Iterable[Mapping]) -> str | None:
    """Đại lượng dẫn xuất đầu tiên có ràng buộc, dùng để chia nấc khi chọn lô."""
    for c in constraints:
        if c.get("quantity") in TTC_LIKE or any(c.get("quantity") in s.DERIVED for s in SPECS.values()):
            return c["quantity"]
    return None


def _bins(kept, target, constraints, n_bins=BINS):
    """Chia các bộ đạt theo `n_bins` nấc bằng nhau của `target`. Trả (cạnh nấc, danh sách nấc)."""
    values = [r[target] for _, r, _ in kept if r.get(target) is not None]
    bounds = [c for c in constraints if c.get("quantity") == target]
    lo = max([b["min"] for b in bounds if b.get("min") is not None], default=min(values, default=0.0))
    hi = min([b["max"] for b in bounds if b.get("max") is not None], default=max(values, default=0.0))
    if hi - lo <= _TOL:
        return [lo, hi], [list(kept)]
    edges = list(np.linspace(lo, hi, n_bins + 1))
    groups = [[] for _ in range(n_bins)]
    for item in kept:
        v = item[1].get(target)
        if v is None:          # TTC vô cùng: thỏa ràng buộc chỉ có cận dưới, xếp vào nấc cuối
            groups[-1].append(item)
            continue
        i = min(max(int((v - lo) / (hi - lo) * n_bins), 0), n_bins - 1)
        groups[i].append(item)
    return edges, groups


def _round_robin(groups, size, rng):
    pools = [rng.sample(g, len(g)) for g in groups]
    picked = []
    while len(picked) < size and any(pools):
        for pool in pools:
            if pool and len(picked) < size:
                picked.append(pool.pop())
    return picked


def select_batch(logical: Mapping, ranges: Mapping[str, tuple[float, float]], constraints: Iterable[Mapping] = (),
                 size: int = BATCH_SIZE, *, seed: int = 0, max_candidates: int = MAX_CANDIDATES,
                 chunk: int = 500, relax: Iterable[str] = ()) -> dict:
    """Cách A (R46): rải ứng viên trong Min/Max, lọc trước esmini, chọn đều theo đại lượng mục tiêu.

    Rải từng đợt `chunk` tới khi có ít nhất 3 × `size` bộ đạt hoặc hết `max_candidates`. Trả
    `selected` (≤ `size` bộ giá trị), `target`, `sampled`, `feasible_count`, `rejected_by_reason`, `enough`.
    """
    import random

    constraints = list(constraints)
    ranges = {k: (float(lo), float(hi)) for k, (lo, hi) in ranges.items()}
    rng = random.Random(seed)
    screened = []
    while len(screened) < max_candidates and sum(code is None for *_, code in screened) < 3 * size:
        batch = sample_candidates(ranges, min(chunk, max_candidates - len(screened)), rng)
        screened += _screen(logical, batch, constraints, ranges, relax)
    kept = [item for item in screened if item[2] is None]
    target = target_quantity(constraints)
    groups = _bins(kept, target, constraints)[1] if target else [kept]
    picked = _round_robin(groups, size, rng)
    return dict(model_version=MODEL_VERSION, target=target, batch_size=size, sampled=len(screened),
                feasible_count=len(kept), enough=len(picked) >= size,
                rejected_by_reason=dict(Counter(code for *_, code in screened if code is not None)),
                selected=[dict(values) for values, _, _ in picked])


def preview_batch(logical: Mapping, ranges: Mapping[str, tuple[float, float]], constraints: Iterable[Mapping] = (),
                  size: int = BATCH_SIZE, *, samples: int = PREVIEW_SAMPLES, seed: int = 0,
                  relax: Iterable[str] = ()) -> dict:
    """Xem trước lô theo cách A cho LLM và engineer: tỉ lệ đạt, có đủ lô không, lô sẽ trông thế nào."""
    import random

    constraints = list(constraints)
    ranges = {k: (float(lo), float(hi)) for k, (lo, hi) in ranges.items()}
    rng = random.Random(seed)
    relax = sorted(set(relax))
    screened = _screen(logical, sample_candidates(ranges, samples, rng), constraints, ranges, relax)
    kept = [item for item in screened if item[2] is None]
    target = target_quantity(constraints)
    out = {"model_version": MODEL_VERSION, "batch_size": size, "relax": relax, "sampled": len(screened),
           "feasible_count": len(kept), "yield": round(len(kept) / len(screened), 4) if screened else 0.0,
           "enough": len(kept) >= size,
           "rejected_by_reason": dict(Counter(code for *_, code in screened if code is not None)),
           "kept_ranges": {}, "target": target, "distribution": [], "examples": [],
           "ranges": {k: list(v) for k, v in ranges.items()}}
    if not kept:
        return out
    out["kept_ranges"] = {k: [round(min(v[k] for v, _, _ in kept), 3), round(max(v[k] for v, _, _ in kept), 3)]
                          for k in ranges}
    groups = [kept]
    if target:
        edges, groups = _bins(kept, target, constraints)
        if len(edges) == len(groups) + 1:
            out["distribution"] = [{"from": round(a, 3), "to": round(b, 3), "count": len(g)}
                                   for a, b, g in zip(edges[:-1], edges[1:], groups)]
    examples = _round_robin(groups, 3, rng)
    for values, result, _ in examples:
        item = dict(values={k: round(v, 3) for k, v in values.items()},
                    predicted_conflict=result["predicted_conflict"])
        if target:
            item[target] = result.get(target)
        out["examples"].append(item)
    return out


def default_parameters(logical: Mapping, cfg=GENERATOR_CFG) -> list[dict]:
    """Danh sách tham số đầu vào với khoảng đề xuất (hệ số 0,8/1,2 như `suggested_range`).

    Dùng khi chạy độc lập (CLI, test) hoặc Scenario cũ thiếu Parameter mới của R45.
    """
    from ..pipeline_core.parameters import suggested_range

    spec = spec_for(logical)
    out = []
    for key, value in observed_values(logical).items():
        lo, hi = suggested_range(round(value, 3), cfg, spec.UNITS[key])
        out.append(dict(key=key, label=spec.LABELS[key], unit=spec.UNITS[key], observed=round(value, 3),
                        range_min=lo, range_max=hi))
    return out
