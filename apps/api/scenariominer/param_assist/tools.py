"""Ngữ cảnh và ba hàm chỉ đọc mà LLM gọi được (R47).

`AssistSession` giữ bản ghi logic và Min/Max đã lưu của một scenario. Mọi con số LLM thấy đều do
các hàm ở đây tính. Ngữ cảnh chỉ gồm loại tình huống, tham số đầu vào, đại lượng dẫn xuất tại giá
trị đo và ngưỡng; không có log, `scene_id`, track id, path, token hay thông tin tài khoản.
"""
from __future__ import annotations

import json
import math
import time
from collections.abc import Iterable, Mapping

from ..pipeline_core.logical import GENERATOR_CFG
from ..pipeline_core.physics_check import PHYSICS_LIMITS
from . import derived as d


class NotEligibleError(ValueError):
    """Scenario không đủ điều kiện dùng gợi ý tham số (R47)."""


def eligibility_errors(logical: Mapping) -> list[str]:
    errors = []
    if logical.get("event_type") not in d.EVENT_TYPES:
        return [f"Loại tình huống chưa hỗ trợ: {logical.get('event_type')!r}."]
    for key in ("ego_profile", "actor_profile", "duration"):
        if not logical.get(key):
            errors.append(f"Bản ghi logic thiếu {key}.")
    if logical["event_type"] == "cut_in" and logical.get("lc_duration_defaulted", True):
        errors.append("Cut-in không đo được thời gian đổi làn (R26).")
    if logical["event_type"] == "pedestrian_crossing" and not float(logical.get("ped_v") or 0) > 0:
        errors.append("Người đi bộ không có tốc độ đo được.")
    return errors


RELAX_DESCRIPTIONS = {
    ("cut_in", "ACTOR_NOT_AHEAD"): "Xe chen ở phía trước ego lúc bắt đầu chen. Bỏ khi muốn ca ego vượt lên trước xe chen.",
    ("cut_in", "EGO_TOO_SLOW"): "Ego chạy ít nhất 2 m/s lúc bắt đầu chen. Bỏ khi muốn ca ego gần như đứng yên.",
    ("cut_in", "NOT_CUT_IN_THW"): ("Lúc xe chen vào giữa làn, THW ≤ 2 s (định nghĩa cut-in của detector). Bỏ khi muốn ca "
                                   "xe chen vào xa hoặc chen hụt (ego vượt lên trước)."),
    ("hard_braking", "ACTOR_NOT_AHEAD"): "Xe trước ở phía trước ego lúc bắt đầu phanh.",
    ("hard_braking", "NOT_HARD_BRAKING"): ("Phanh ≥ 3 m/s² và tốc độ trước phanh ≥ 5 m/s (định nghĩa phanh gấp của "
                                           "detector). Bỏ khi muốn ca phanh nhẹ hoặc phanh ở tốc độ thấp."),
}


def _public(result: Mapping) -> dict:
    """Kết quả `evaluate` gửi cho LLM, bỏ trường nội bộ."""
    return {k: v for k, v in result.items() if k not in ("model_version",)}


class AssistSession:
    def __init__(self, logical: Mapping, parameters: Iterable[Mapping] | None = None,
                 batch_size: int = d.BATCH_SIZE):
        errors = eligibility_errors(logical)
        if errors:
            raise NotEligibleError(" ".join(errors))
        self.logical = logical
        self.event_type = logical["event_type"]
        params = list(parameters) if parameters is not None else d.default_parameters(logical)
        allowed = d.input_keys(logical)
        by_key = {p["key"]: p for p in params if p.get("key") in allowed}
        self.parameters = [by_key[k] for k in allowed if k in by_key]
        self.ranges = d.ranges_from_parameters(self.parameters, logical)
        self.inputs = tuple(self.ranges)
        self.quantities = self.inputs + d.derived_keys(self.event_type)
        self.relaxable = d.relaxable_codes(self.event_type)
        self.batch_size = int(batch_size)
        self._context = None

    # ------------------------------------------------------------ ngữ cảnh

    def context(self) -> dict:
        if self._context is None:
            unit = d.units(self.event_type)
            label = d.labels(self.event_type)
            observed = d.evaluate(self.logical, {}, self.ranges)
            vehicle, ped = PHYSICS_LIMITS["vehicle"], PHYSICS_LIMITS["pedestrian"]
            self._context = dict(
                event_type=self.event_type,
                ego_synthetic=bool(self.logical.get("ego_synthetic")),
                ego_reacts=False,
                window_s=round(float(self.logical["duration"]), 2),
                batch=dict(size=self.batch_size, how=(
                    "Lô rải ngẫu nhiên đều nhiều ứng viên trong Min/Max, mô hình nhanh lọc giữ bộ khả thi và thỏa "
                    "ràng buộc trước esmini, rồi chọn đều theo đại lượng mục tiêu. Ràng buộc đi kèm lô; "
                    "Min/Max không cần thu hẹp, chỉ nới khi không đủ bộ đạt.")),
                parameters=[dict(key=p["key"], label=label[p["key"]], unit=unit[p["key"]],
                                 observed=round(float(observed["values"][p["key"]]), 3),
                                 min=float(p["range_min"]), max=float(p["range_max"]),
                                 **dict(zip(("allowed_min", "allowed_max"), self.allowed_range(p["key"]) or ())))
                            for p in self.parameters],
                derived_quantities=[dict(key=k, label=label[k], unit=unit[k])
                                    for k in d.derived_keys(self.event_type)],
                derived_at_observed=_public(observed),
                rejection_codes=list(d.rejection_codes(self.event_type)),
                relaxable_conditions=[dict(code=c, meaning=RELAX_DESCRIPTIONS[(self.event_type, c)])
                                      for c in self.relaxable],
                thresholds=dict(
                    ttc_serious_s=GENERATOR_CFG["TTC_SERIOUS"], ttc_slight_s=GENERATOR_CFG["TTC_SLIGHT"],
                    vehicle_accel_max_mps2=vehicle["accel_max"], vehicle_decel_max_mps2=vehicle["decel_max"],
                    pedestrian_speed_max_mps=ped["speed_max"], pedestrian_accel_max_mps2=ped["accel_max"],
                    **d.spec_for(self.event_type).THRESHOLDS),
            )
        return self._context

    # ------------------------------------------------------------ hàm cho LLM

    def compute_derived(self, values: Mapping | None) -> dict:
        values = {k: v for k, v in (values or {}).items() if v is not None}
        unknown = set(values) - set(self.inputs)
        if unknown:
            return {"error": f"Khóa không phải tham số đầu vào: {sorted(unknown)}. Dùng {list(self.inputs)}."}
        bad = [k for k, v in values.items() if not d._finite(v)]
        if bad:
            return {"error": f"Giá trị phải là số hữu hạn: {bad}."}
        result = _public(d.evaluate(self.logical, values, self.ranges))
        if "OUT_OF_RANGE" in result["rejections"]:
            result["note"] = "Bộ giá trị nằm ngoài Min/Max đã lưu; đại lượng vẫn tính để tham khảo."
        return result

    def search_domain(self, search_ranges: Iterable[Mapping] | None) -> tuple[dict, list[str]]:
        """Miền tìm = Min/Max đã lưu, thay bằng `search_ranges` cho khóa được nêu. Trả (miền, lỗi).

        Khóa được nới kiểm V1 kèm giá trị đo (giới hạn bám log của R44); khóa giữ nguyên chỉ kiểm
        ràng buộc chéo, để scenario cũ có Min/Max lưu từ trước V1 không làm hỏng mọi đề xuất.
        """
        domain = dict(self.ranges)
        changed: set[str] = set()
        errors = []
        for i, r in enumerate(search_ranges or []):
            key = r.get("key") if isinstance(r, Mapping) else None
            if key not in self.inputs:
                errors.append(f"search_ranges[{i}]: khóa không phải tham số đầu vào: {key!r}.")
                continue
            lo, hi = r.get("min"), r.get("max")
            if not (d._finite(lo) and d._finite(hi)):
                errors.append(f"search_ranges[{i}] {key}: min/max phải là số hữu hạn.")
                continue
            domain[key] = (float(lo), float(hi))
            changed.add(key)
        if not errors:
            from ..pipeline_core.validators import validate_ranges

            by_key = {p["key"]: p for p in self.parameters}
            items = []
            for k, (lo, hi) in domain.items():
                item = dict(key=k, range_min=lo, range_max=hi, unit=by_key[k].get("unit", ""))
                if k in changed:
                    item["observed"] = by_key[k].get("observed")
                items.append(item)
            try:
                validate_ranges(items, event_type=self.event_type)
            except ValueError as exc:
                errors.append(f"search_ranges: {exc}")
        return domain, errors

    def allowed_range(self, key: str) -> tuple[float, float] | None:
        """Khoảng V1 cho phép của một tham số theo giá trị đo (R44); None khi không có giá trị đo."""
        from ..pipeline_core.variants import allowed_range_for_observed

        p = next((x for x in self.parameters if x["key"] == key), None)
        if p is None or not d._finite(p.get("observed")):
            return None
        return allowed_range_for_observed(self.event_type, key, float(p["observed"]), str(p.get("unit") or ""))

    def preview_batch(self, constraints: Iterable[Mapping] | None,
                      ranges: Iterable[Mapping] | None = None, relax: Iterable[str] | None = None) -> dict:
        constraints = [dict(c) for c in (constraints or [])]
        relax = list(relax or [])
        errors = d.validate_constraints(constraints, self.quantities) + d.validate_relax(relax, self.event_type)
        domain, range_errors = self.search_domain(ranges)
        errors += range_errors
        if errors:
            return {"error": " ".join(errors)}
        result = d.preview_batch(self.logical, domain, constraints, self.batch_size, relax=relax)
        result.pop("model_version", None)
        return result

    # ------------------------------------------------------------ điều phối gọi hàm

    def call(self, name: str, arguments: str | Mapping | None) -> dict:
        try:
            args = json.loads(arguments) if isinstance(arguments, str) else dict(arguments or {})
        except (TypeError, ValueError):
            return {"error": "Tham số hàm không phải JSON hợp lệ."}
        if name == "get_scenario_context":
            return self.context()
        if name == "compute_derived":
            return self.compute_derived(args.get("values"))
        if name == "preview_batch":
            return self.preview_batch(args.get("constraints"), args.get("ranges"), args.get("relax"))
        return {"error": f"Không có hàm {name!r}."}

    def timed_call(self, name: str, arguments) -> tuple[dict, int]:
        start = time.perf_counter()
        result = self.call(name, arguments)
        return result, int((time.perf_counter() - start) * 1000)

    # ------------------------------------------------------------ schema cho Claude API

    @staticmethod
    def _nullable_number() -> dict:
        return {"anyOf": [{"type": "number"}, {"type": "null"}]}

    def _constraint_schema(self) -> dict:
        return {"type": "object", "additionalProperties": False, "required": ["quantity", "min", "max"],
                "properties": {"quantity": {"type": "string", "enum": list(self.quantities)},
                               "min": self._nullable_number(), "max": self._nullable_number()}}

    def _range_schema(self) -> dict:
        return {"type": "object", "additionalProperties": False, "required": ["key", "min", "max"],
                "properties": {"key": {"type": "string", "enum": list(self.inputs)},
                               "min": {"type": "number"}, "max": {"type": "number"}}}

    def _relax_property(self) -> dict:
        """Trường `relax` chỉ có khi loại tình huống có điều kiện đúng chuẩn bỏ được."""
        if not self.relaxable:
            return {}
        return {"relax": {"type": "array", "items": {"type": "string", "enum": list(self.relaxable)}}}

    def tool_schemas(self) -> list[dict]:
        """Ba hàm cho Messages API, `strict: true` để tham số luôn đúng schema."""
        values = {"type": "object", "additionalProperties": False, "required": list(self.inputs),
                  "properties": {k: self._nullable_number() for k in self.inputs}}
        return [
            {"name": "get_scenario_context", "strict": True,
             "description": "Tham số đầu vào (giá trị đo, Min/Max), đại lượng dẫn xuất tại giá trị đo và ngưỡng.",
             "input_schema": {"type": "object", "additionalProperties": False, "properties": {}, "required": []}},
            {"name": "compute_derived", "strict": True,
             "description": ("Tính đại lượng dẫn xuất và tính khả thi cho MỘT bộ giá trị đầu vào bằng mô hình "
                             "động học nhanh. Giá trị null giữ giá trị đo."),
             "input_schema": {"type": "object", "additionalProperties": False, "required": ["values"],
                              "properties": {"values": values}}},
            {"name": "preview_batch", "strict": True,
             "description": ("Xem trước lô nếu áp ràng buộc: rải ứng viên trong Min/Max (nới bằng `ranges` cho "
                             "khóa được nêu), lọc bằng mô hình nhanh. Trả tỉ lệ đạt, có đủ lô không (`enough`), "
                             "số bị loại theo lý do, khoảng giá trị của các bộ đạt, phân bố đại lượng mục tiêu "
                             "theo 5 nấc và vài bộ ví dụ."),
             "input_schema": {"type": "object", "additionalProperties": False,
                              "required": ["constraints", "ranges", *self._relax_property()],
                              "properties": {"constraints": {"type": "array", "items": self._constraint_schema()},
                                             "ranges": {"type": "array", "items": self._range_schema()},
                                             **self._relax_property()}}},
        ]

    def output_schema(self) -> dict:
        """`output_config.format` cho câu trả lời cuối (structured outputs)."""
        return {"type": "json_schema", "schema": {
            "type": "object", "additionalProperties": False,
            "required": ["constraints", *self._relax_property(), "search_ranges", "explanation"],
            "properties": {"constraints": {"type": "array", "items": self._constraint_schema()},
                           **self._relax_property(),
                           "search_ranges": {"type": "array", "items": self._range_schema()},
                           "explanation": {"type": "string"}}}}


def round_range(lo: float, hi: float) -> tuple[float, float]:
    lo, hi = round(lo, 3), round(hi, 3)
    return (lo, hi) if lo <= hi else (hi, lo)


def range_changes(session: AssistSession, search_ranges: Iterable[Mapping]) -> list[dict]:
    """Min/Max hiện tại → Min/Max nới theo `search_ranges`, chỉ cho khóa thực sự đổi (R47)."""
    out = []
    for r in search_ranges:
        lo, hi = round_range(float(r["min"]), float(r["max"]))
        cur = session.ranges[r["key"]]
        if math.isclose(lo, cur[0], abs_tol=1e-3) and math.isclose(hi, cur[1], abs_tol=1e-3):
            continue
        out.append(dict(key=r["key"], current_min=cur[0], current_max=cur[1], min=lo, max=hi))
    return out
