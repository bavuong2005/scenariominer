"""Lô biến thể theo mức nguy hiểm (R51): chọn Concrete Scenario trải đều theo mức xung đột dự đoán.

Dùng mô hình nhanh R46 (`derived.evaluate`) để dự đoán `min_ttc` và va chạm của mỗi ứng viên, chia
ứng viên theo bốn mức của `ttc_level`, rồi chọn theo hạn ngạch và khử trùng bằng điểm xa nhất. Không
cần ràng buộc hay LLM. Đây là ước tính để chọn; mức kiểm chứng là mức đo trên esmini.
"""
from __future__ import annotations

import random
from collections import Counter
from collections.abc import Iterable, Mapping

import numpy as np

from ..pipeline_core.variants import allowed_range_for_observed, parameter_bounds
from . import derived

SELECTION_VERSION = "1.0.0"
LEVELS = ("va_cham", "nghiem_trong", "nhe", "khong")      # thứ tự ưu tiên, nguy hiểm trước
LEVEL_LABELS = {"va_cham": "Va chạm", "nghiem_trong": "Rất nguy hiểm", "nhe": "Nguy hiểm", "khong": "An toàn"}
WEIGHTS = (3, 3, 2, 2)    # tỉ trọng hạn ngạch theo LEVELS; nhóm chốt 2026-12-04
SAMPLES = 2000            # ứng viên mỗi tầng (Min/Max đã lưu, miền nới); tổng ≤ derived.MAX_CANDIDATES
DUPLICATE_DISTANCE = 0.02  # khoảng cách chuẩn hóa dưới mức này coi là trùng
COUNT_MIN, COUNT_MAX = 1, 50
_TOL = 1e-9


def quotas(count: int) -> dict[str, int]:
    """Hạn ngạch mỗi mức theo `WEIGHTS`, chia phần dư lớn nhất; hòa thì ưu tiên mức nguy hiểm hơn."""
    total = sum(WEIGHTS)
    exact = [count * w / total for w in WEIGHTS]
    base = [int(x) for x in exact]
    order = sorted(range(len(LEVELS)), key=lambda i: (-(exact[i] - base[i]), i))
    for i in order[:count - sum(base)]:
        base[i] += 1
    return dict(zip(LEVELS, base))


def widened_ranges(logical: Mapping, ranges: Mapping[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
    """Miền nới: khoảng bám log V1 (R44) giao khoảng policy, luôn chứa Min/Max đã lưu."""
    event_type = logical["event_type"]
    unit_of = derived.units(event_type)
    observed = derived.observed_values(logical)
    out = {}
    for key, (lo, hi) in ranges.items():
        wide_lo, wide_hi = allowed_range_for_observed(event_type, key, observed.get(key, lo), unit_of.get(key, ""))
        policy = parameter_bounds(event_type, key)
        if policy is not None:
            wide_lo, wide_hi = max(wide_lo, policy[0]), min(wide_hi, policy[1])
        out[key] = (round(min(lo, wide_lo), 6), round(max(hi, max(wide_lo, wide_hi)), 6))
    return out


def _vector(values: Mapping[str, float], keys: list[str], fallback: Mapping[str, float],
            scale: Mapping[str, tuple[float, float]]) -> np.ndarray:
    out = []
    for key in keys:
        lo, hi = scale[key]
        value = values.get(key, fallback.get(key, lo))
        out.append((float(value) - lo) / (hi - lo))
    return np.array(out, dtype=float)


def _outside(values: Mapping[str, float], ranges: Mapping[str, tuple[float, float]]) -> bool:
    return any(not ranges[k][0] - 1e-6 <= v <= ranges[k][1] + 1e-6 for k, v in values.items() if k in ranges)


class _Pool:
    """Ứng viên của một mức: tầng 1 trước tầng 2; giữ khoảng cách nhỏ nhất tới tập tham chiếu."""

    def __init__(self):
        self.items: list[tuple[dict, dict, bool]] = []   # (values, kết quả evaluate, từ tầng 2)

    def freeze(self, keys, fallback, scale, reference: np.ndarray):
        self.points = (np.array([_vector(v, keys, fallback, scale) for v, _, _ in self.items])
                       if self.items else np.zeros((0, len(keys))))
        self.tier2 = np.array([t for _, _, t in self.items], dtype=bool)
        self.alive = np.ones(len(self.items), dtype=bool)
        self.dist = np.full(len(self.items), np.inf)
        for point in reference:
            self.update(point)

    def update(self, point: np.ndarray):
        if len(self.items) and self.points.shape[1]:
            self.dist = np.minimum(self.dist, np.linalg.norm(self.points - point, axis=1))
        elif len(self.items):
            self.dist = np.zeros(len(self.items))   # không tham số nào thay đổi được: mọi bộ đều trùng

    def pick(self) -> int | None:
        usable = self.alive & (self.dist >= DUPLICATE_DISTANCE)
        if not usable.any():
            return None
        tier = usable & ~self.tier2 if (usable & ~self.tier2).any() else usable
        index = int(np.argmax(np.where(tier, self.dist, -1.0)))
        self.alive[index] = False
        return index


def select_by_criticality(logical: Mapping, parameters: Iterable[Mapping], count: int, *,
                          existing: Iterable[Mapping[str, float]] = (), seed: int | None = None) -> dict:
    """Chọn `count` bộ giá trị theo R51. Trả `selected` (values, predicted_level, predicted_min_ttc,
    widened) cùng thống kê theo mức. Thiếu ứng viên thì `selected` ngắn hơn `count`, không nâng lỗi.
    Lỗi đầu vào (không có tham số đầu vào, `count` ngoài khoảng) nâng `ValueError`.
    """
    if not COUNT_MIN <= count <= COUNT_MAX:
        raise ValueError(f"Số biến thể cần nằm trong khoảng {COUNT_MIN}–{COUNT_MAX}.")
    ranges = {k: (float(lo), float(hi)) for k, (lo, hi) in
              derived.ranges_from_parameters(list(parameters), logical).items()}
    if not ranges:
        raise ValueError("Kịch bản này không có tham số đầu vào để sinh biến thể.")
    relax = derived.relaxable_codes(logical["event_type"])   # chỉ điều kiện cứng (R51 mục 4)
    rng = random.Random(seed)
    quota = quotas(count)
    pools = {level: _Pool() for level in LEVELS}
    rejected = Counter()

    def screen(domain, tier2):
        batch = derived.sample_candidates(domain, SAMPLES, rng)
        counts = Counter()
        for values, result, code in derived._screen(logical, batch, (), domain, relax):
            if code is not None:
                rejected[code] += 1
                continue
            level = result.get("predicted_conflict")
            if level in pools:
                pools[level].items.append((values, result, tier2 and _outside(values, ranges)))
                counts[level] += 1
        return counts

    tier1 = screen(ranges, False)
    wide = None
    short = [level for level in LEVELS if tier1[level] < quota[level]]
    if short:
        wide = widened_ranges(logical, ranges)
        snapshot = {level: len(pools[level].items) for level in LEVELS}
        screen(wide, True)
        for level in LEVELS:   # tầng 2 chỉ bù các mức thiếu
            if level not in short:
                pools[level].items = pools[level].items[:snapshot[level]]

    scale_src = wide or ranges
    keys = [k for k in sorted(scale_src) if scale_src[k][1] - scale_src[k][0] > _TOL]
    observed = derived.observed_values(logical)
    reference = [_vector(observed, keys, observed, scale_src)]
    reference += [_vector(dict(v), keys, observed, scale_src) for v in existing]
    for pool in pools.values():
        pool.freeze(keys, observed, scale_src, np.array(reference))

    selected: list[tuple[str, dict, dict, bool]] = []
    taken = Counter()

    def take(level) -> bool:
        pool = pools[level]
        index = pool.pick()
        if index is None:
            return False
        values, result, tier2 = pool.items[index]
        point = pool.points[index]
        for other in pools.values():
            other.update(point)
        selected.append((level, values, result, tier2))
        taken[level] += 1
        return True

    exhausted = set()
    while len(selected) < count:          # vòng theo hạn ngạch
        progressed = False
        for level in LEVELS:
            if taken[level] < quota[level] and level not in exhausted and len(selected) < count:
                if take(level):
                    progressed = True
                else:
                    exhausted.add(level)
        if not progressed:
            break
    while len(selected) < count:          # phần thiếu: chuyển cho mức còn ứng viên theo thứ tự ưu tiên
        progressed = False
        for level in LEVELS:
            if level not in exhausted and len(selected) < count:
                if take(level):
                    progressed = True
                else:
                    exhausted.add(level)
        if not progressed:
            break

    strata = [dict(level=level, label=LEVEL_LABELS[level], quota=quota[level], selected=taken[level],
                   available=len(pools[level].items),
                   widened=sum(1 for lv, _, _, w in selected if lv == level and w)) for level in LEVELS]
    return dict(
        mode="criticality", selection_version=SELECTION_VERSION, model_version=derived.MODEL_VERSION,
        ego_synthetic=bool(logical.get("ego_synthetic")), requested=count, enough=len(selected) >= count,
        sampled=SAMPLES, sampled_widened=SAMPLES if wide else 0,
        feasible_count=sum(len(p.items) for p in pools.values()), rejected_by_reason=dict(rejected),
        strata=strata, ranges={k: list(v) for k, v in ranges.items()},
        widened_ranges={k: list(v) for k, v in wide.items()} if wide else None,
        selected=[dict(values={k: round(float(v), 6) for k, v in values.items()}, predicted_level=level,
                       predicted_min_ttc=result.get("min_ttc"), widened=bool(tier2))
                  for level, values, result, tier2 in selected],
    )


PICKED_MAX = 50


def check_picked(logical: Mapping, parameters: Iterable[Mapping],
                 items: Iterable[Mapping[str, float]]) -> tuple[list[dict], list[dict]]:
    """R52: kiểm lại các bộ engineer đã tick từ gợi ý. Trả (đạt, bị loại).

    Mỗi bộ phải có đúng các khóa đầu vào của scenario (sai thì nâng `KeyError`, cả lô bị từ chối).
    Bộ đạt khi qua điều kiện cứng R46 trong miền nới R51; `predicted_*` và `widened` tính lại ở đây.
    """
    ranges = {k: (float(lo), float(hi)) for k, (lo, hi) in
              derived.ranges_from_parameters(list(parameters), logical).items()}
    if not ranges:
        raise ValueError("Kịch bản này không có tham số đầu vào để sinh biến thể.")
    items = [dict(item) for item in items]
    for values in items:
        if set(values) != set(ranges):
            raise KeyError("Mỗi kịch bản đã chọn cần đủ và đúng các tham số đầu vào của kịch bản nguồn.")
    wide = widened_ranges(logical, ranges)
    relax = derived.relaxable_codes(logical["event_type"])
    accepted, rejected = [], []
    for values, result, code in derived._screen(logical, items, (), wide, relax):
        clean = {k: round(float(v), 6) for k, v in values.items()}
        if code is not None:
            rejected.append({"values": clean, "reason": code})
            continue
        accepted.append(dict(values=clean, predicted_level=result.get("predicted_conflict"),
                             predicted_min_ttc=result.get("min_ttc"), widened=_outside(clean, ranges)))
    return accepted, rejected


def summary_message(created: int, requested: int) -> str:
    return f"Tạo được {created}/{requested} biến thể từ kịch bản gốc."
