"""Mục tiêu bằng lời → ràng buộc tham số (R47), Claude API: tool use `strict` + structured outputs.

LLM chỉ dịch mục tiêu thành `constraints` (và `search_ranges` khi cần nới Min/Max). Mọi phép tính do
`AssistSession` làm. Cách A: ràng buộc đi kèm lô, lô lọc ứng viên trước esmini; backend kiểm lại đầu ra
và tự chạy `preview_batch` để báo lô sẽ ra sao.
Kết quả là bản ghi theo bảng `ParameterAssist` (`docs/data_model.md`), chưa ghi DB.
"""
from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable, Iterable, Mapping

from .derived import BATCH_SIZE
from .tools import AssistSession, range_changes

PROMPT_VERSION = "2.2.0"
PROVIDER = "anthropic"
DEFAULT_MODEL = "claude-opus-5-5"
MAX_TOKENS = 16000
EFFORT = "medium"           # đặt rõ: mặc định của Claude Opus 5.5 là medium
FALLBACK_BETA = "server-side-fallback-2026-07-01"
MAX_GOAL_CHARS = 500
MAX_TOOL_CALLS = 8
TIMEOUT_S = 45.0
_SMALL_INT = 10     # số nguyên nhỏ (đếm, thứ tự) không cần đối chiếu

SYSTEM_PROMPT = """Bạn là trợ lý cho kỹ sư kiểm thử xe tự lái, giúp chọn tham số cho kịch bản mô phỏng.
Kỹ sư gõ mục tiêu bằng lời (có thể mơ hồ, có lỗi gõ như "TCC" thay cho "TTC"). Bạn dịch mục tiêu thành
RÀNG BUỘC có cấu trúc. Ràng buộc đi kèm lô: lô rải nhiều ứng viên trong Min/Max, mô hình nhanh lọc giữ bộ
thỏa ràng buộc trước esmini, rồi chọn đều theo đại lượng mục tiêu. Vì vậy KHÔNG cần thu hẹp Min/Max.

Quy tắc:
1. Không tự tính số. Mọi con số phải lấy từ ngữ cảnh hoặc kết quả hàm. Dùng compute_derived để xem một bộ
   giá trị cụ thể, preview_batch để xem lô sẽ ra sao nếu áp ràng buộc. Luôn gọi preview_batch trước khi trả lời.
2. Ưu tiên ràng buộc trên đại lượng dẫn xuất (TTC, khoảng hở...) thay vì chỉnh từng tham số đầu vào: các
   tham số liên quan nhau, chỉnh riêng lẻ dễ ra tổ hợp vô nghĩa. Thêm ràng buộc trên tham số đầu vào chỉ khi
   mục tiêu nói rõ (ví dụ "ego chạy nhanh").
3. Ngưỡng xung đột FHWA SSAM: TTC ≤ ttc_serious_s là nghiêm trọng, đến ttc_slight_s là nhẹ, va chạm khi hộp
   bao chồng nhau. "Gắt hơn", "nguy hiểm hơn", "sát hơn" nghĩa là TTC hoặc khoảng hở nhỏ hơn giá trị đo;
   "an toàn hơn" là ngược lại. TTC null nghĩa là không tiếp cận (vô cùng).
4. search_ranges chỉ để NỚI Min/Max: khi mục tiêu cần giá trị ngoài Min/Max hiện tại, hoặc khi preview_batch
   báo enough = false. Không dùng search_ranges để thu hẹp. Không cần thì để mảng rỗng. Khoảng nới phải nằm
   trong allowed_min–allowed_max của tham số (V1, giữ biến thể gần log gốc); vượt thì bị loại.
5. preview_batch cho feasible_count = 0 thì nới ràng buộc hoặc nới Min/Max rồi thử lại; vẫn không được thì
   trả ràng buộc gần nhất và giải thích bằng rejected_by_reason.
6. explanation: tiếng Việt, tối đa 6 câu, theo thứ tự: (a) bạn hiểu mục tiêu thế nào; (b) ràng buộc sẽ áp vào
   lô; (c) tỉ lệ đạt trong Min/Max và có đủ lô không (batch.size bộ); (d) khoảng giá trị của các bộ đạt
   (kept_ranges) và phân bố đại lượng mục tiêu; (e) nếu nới Min/Max thì nói nới khóa nào, vì sao; (f) lưu ý:
   ego không phản ứng (phát lại tốc độ log nhân hệ số), nên kết quả đo mức nguy hiểm khi ego không làm gì;
   nếu ego_synthetic là true, nói rõ các đại lượng có ego là trên xe minh họa.
7. Mặc định lô giữ các điều kiện đúng chuẩn (relaxable_conditions trong ngữ cảnh) để kịch bản giống tình huống
   detector nhận. Chỉ đặt relax khi mục tiêu nói rõ một ca ngoài chuẩn, ví dụ "ego vượt lên trước khi xe chen kịp
   chen" (bỏ ACTOR_NOT_AHEAD và NOT_CUT_IN_THW) hay "phanh nhẹ" (bỏ NOT_HARD_BRAKING). Khi bỏ, thêm ràng buộc nhắm
   đúng ca đó (ví dụ gap_at_lc_start ≤ 0 cho ca ego vượt trước) và nói rõ trong explanation điều kiện nào đã bỏ.
   Truyền cùng relax vào preview_batch.
8. Chỉ dùng khóa và đại lượng có trong ngữ cảnh. Bạn không sửa Min/Max, không sinh kịch bản; engineer bấm áp.
"""


def _record(goal: str, model: str | None) -> dict:
    return dict(kind="intent", prompt_text=goal, status=None, error_code=None, provider=PROVIDER, model=model,
                prompt_version=PROMPT_VERSION, request_context=None, tool_calls=[], raw_output=None,
                proposal=None, validation=None, input_tokens=None, output_tokens=None, latency_ms=0)


def _finish(record: dict, status: str, error_code: str | None, started: float, clock) -> dict:
    record.update(status=status, error_code=error_code, latency_ms=int((clock() - started) * 1000))
    return record


_PLACEHOLDER_KEYS = {"sk-ant-your-key-here", "sk-ant-...", "changeme"}


def config_from_env() -> tuple[str | None, str]:
    """(API key, model) từ môi trường. Key mẫu coi như chưa có; model mặc định `claude-opus-5-5`."""
    key = (os.environ.get("ANTHROPIC_API_KEY") or "").strip() or None
    if key in _PLACEHOLDER_KEYS or (key and "your" in key.lower()):
        key = None
    model = (os.environ.get("PARAM_LLM_MODEL") or "").strip() or DEFAULT_MODEL
    return key, model


def _default_client(api_key: str):
    import anthropic

    return anthropic.Anthropic(api_key=api_key, max_retries=0)


def check_connection(client=None, model: str | None = None, api_key: str | None = None) -> dict:
    """Kiểm key và model bằng `models.retrieve` (không tốn token). Không in key."""
    env_key, env_model = config_from_env()
    api_key, model = api_key or env_key, model or env_model
    if client is None:
        if not api_key:
            return dict(ok=False, error="Thiếu ANTHROPIC_API_KEY (hoặc vẫn là key mẫu).")
        client = _default_client(api_key)
    try:
        info = client.models.retrieve(model)
    except Exception as exc:  # noqa: BLE001 - báo lỗi provider cho người chạy
        out = dict(ok=False, model=model, error=f"{type(exc).__name__}: {exc}"[:500])
        try:   # model không có: liệt kê model key này dùng được
            out["available_models"] = sorted(m.id for m in client.models.list())[:60]
        except Exception:  # noqa: BLE001
            pass
        return out
    return dict(ok=True, model=getattr(info, "id", model), provider=PROVIDER)


# ------------------------------------------------------------------ đối chiếu số trong lời giải thích

_NUMBER = re.compile(r"(?<![\w.,])-?\d+(?:[.,]\d+)*(?![\w])")


def _readings(token: str) -> list[tuple[float, int]]:
    """Các cách đọc một số viết tay: (giá trị, số chữ số thập phân). '1,5' = '1.5'; '4.096' có thể là 4096."""
    out = []
    parts = re.split(r"[.,]", token.lstrip("-"))
    sign = -1 if token.startswith("-") else 1
    if len(parts) == 1:
        out.append((sign * float(parts[0]), 0))
    elif len(parts) == 2:
        out.append((sign * float(f"{parts[0]}.{parts[1]}"), len(parts[1])))
    if len(parts) >= 2 and all(len(p) == 3 for p in parts[1:]):
        out.append((sign * float("".join(parts)), 0))
    return out


def _collect_numbers(obj, out: set[float]) -> None:
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        out.add(float(obj))
    elif isinstance(obj, Mapping):
        for v in obj.values():
            _collect_numbers(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_numbers(v, out)


def unverified_numbers(text: str, *sources) -> list[str]:
    """Số trong lời giải thích không khớp (làm tròn theo số chữ số viết, hoặc lệch ≤ 1 %) với nguồn."""
    known: set[float] = set()
    for src in sources:
        _collect_numbers(src, known)
    flagged = []
    text = text or ""
    for match in _NUMBER.finditer(text):
        token = match.group()
        readings = _readings(token)
        if text[match.end():match.end() + 2].lstrip().startswith("%"):
            # phần trăm: 3,7 % đối chiếu với tỉ lệ 0,037 (thêm 2 chữ số thập phân)
            readings += [(value / 100, decimals + 2) for value, decimals in readings]
        ok = False
        for value, decimals in readings:
            if decimals == 0 and abs(value) <= _SMALL_INT and value == int(value):
                ok = True
            for k in known:
                if round(k, decimals) == value or abs(k - value) <= 0.01 * max(abs(k), 1e-9):
                    ok = True
                    break
            if ok:
                break
        if not ok:
            flagged.append(token)
    return flagged


# ------------------------------------------------------------------ kiểm đầu ra

def validate_output(session: AssistSession, raw: str | None) -> tuple[str | None, dict | None, dict]:
    """(mã lỗi hoặc None, proposal, validation). Kiểm lại bất kể LLM đã gọi hàm hay chưa."""
    validation = dict(errors=[], warnings=[], batch_preview=None, unverified_numbers=[])
    try:
        out = json.loads(raw or "")
    except ValueError:
        validation["errors"].append("Đầu ra không phải JSON.")
        return "LLM_OUTPUT_INVALID", None, validation
    if not isinstance(out, Mapping) or not isinstance(out.get("constraints"), list) \
            or not isinstance(out.get("search_ranges", []), list) or not isinstance(out.get("explanation"), str):
        validation["errors"].append("Đầu ra sai schema.")
        return "LLM_OUTPUT_INVALID", None, validation
    from . import derived as d

    constraints = [dict(quantity=c.get("quantity"), min=c.get("min"), max=c.get("max"))
                   if isinstance(c, Mapping) else c for c in out["constraints"]]
    relax = out.get("relax") or []
    errors = d.validate_constraints(constraints, session.quantities)
    if not isinstance(relax, list):
        errors.append("relax phải là danh sách.")
        relax = []
    errors += d.validate_relax(relax, session.event_type)
    if not constraints:
        errors.append("Cần ít nhất một ràng buộc.")
    search_ranges = [dict(key=r.get("key"), min=r.get("min"), max=r.get("max")) if isinstance(r, Mapping) else r
                     for r in out.get("search_ranges") or []]
    domain, range_errors = session.search_domain(search_ranges)
    errors += range_errors
    if errors:
        validation["errors"] = errors
        return "LLM_OUTPUT_INVALID", None, validation

    preview = d.preview_batch(session.logical, domain, constraints, session.batch_size, relax=relax)
    validation["batch_preview"] = preview
    if preview["feasible_count"] == 0:
        return "NO_FEASIBLE_POINT", None, validation
    if not preview["enough"]:
        validation["warnings"].append("NOT_ENOUGH_FOR_BATCH")
    proposal = dict(constraints=constraints, relax=sorted(set(relax)), search_ranges=search_ranges,
                    range_changes=range_changes(session, search_ranges), batch_preview=preview,
                    explanation=out["explanation"].strip())
    return None, proposal, validation


# ------------------------------------------------------------------ vòng gọi

def propose(logical: Mapping, parameters: Iterable[Mapping] | None, goal: str, *, client=None,
            model: str | None = None, api_key: str | None = None,
            batch_size: int | None = None, clock: Callable[[], float] = time.monotonic) -> dict:
    """Gọi LLM cho một câu mục tiêu. Trả bản ghi `ParameterAssist` (chưa có id, người gọi, thời điểm).

    `client`: đối tượng kiểu `anthropic.Anthropic` (test truyền bản giả). Không truyền thì đọc
    `ANTHROPIC_API_KEY` (thiếu thì `LLM_UNAVAILABLE`) và `PARAM_LLM_MODEL` (mặc định `claude-opus-5-5`).
    Model từ chối vì an toàn thì API tự chạy lại trên model dự phòng (`fallbacks: "default"`).
    Câu mục tiêu rỗng hoặc dài quá 500 ký tự, scenario không đủ điều kiện: nâng `ValueError`.
    """
    goal = (goal or "").strip()
    if not goal or len(goal) > MAX_GOAL_CHARS:
        raise ValueError(f"Câu mục tiêu cần 1–{MAX_GOAL_CHARS} ký tự.")
    session = AssistSession(logical, parameters, batch_size or BATCH_SIZE)   # NotEligibleError là ValueError
    env_key, env_model = config_from_env()
    model = model or env_model
    record = _record(goal, model)
    started = clock()
    record["request_context"] = session.context()
    if client is None:
        api_key = api_key or env_key
        if not api_key:
            return _finish(record, "unavailable", "LLM_UNAVAILABLE", started, clock)
        client = _default_client(api_key)

    # Messages API, vòng tool use tự quản. Mỗi lượt nối nguyên `response.content` (gồm thinking và
    # tool_use) vào lịch sử, không sửa lượt cũ. Câu trả lời cuối ép theo schema bằng output_config.format.
    messages: list = [{"role": "user", "content": json.dumps(
        {"scenario_context": session.context(), "goal": goal}, ensure_ascii=False)}]
    tools = session.tool_schemas()
    output_config = {"effort": EFFORT, "format": session.output_schema()}
    tokens_in = tokens_out = 0
    raw = None
    for _ in range(MAX_TOOL_CALLS + 2):
        remaining = TIMEOUT_S - (clock() - started)
        if remaining <= 0:
            return _finish(record, "timeout", "LLM_TIMEOUT", started, clock)
        budget_left = MAX_TOOL_CALLS - len(record["tool_calls"])
        try:
            resp = client.beta.messages.create(
                model=model, max_tokens=MAX_TOKENS, system=SYSTEM_PROMPT, messages=messages, tools=tools,
                tool_choice={"type": "auto" if budget_left > 0 else "none"}, output_config=output_config,
                betas=[FALLBACK_BETA], fallbacks="default", timeout=remaining)
        except Exception as exc:  # noqa: BLE001 - lỗi provider ghi vào bản ghi, không nâng
            timeout = "timeout" in type(exc).__name__.lower()
            record["raw_output"] = f"{type(exc).__name__}: {exc}"[:2000]
            return _finish(record, "timeout" if timeout else "error",
                           "LLM_TIMEOUT" if timeout else "LLM_ERROR", started, clock)
        usage = getattr(resp, "usage", None)
        if usage is not None:
            tokens_in += getattr(usage, "input_tokens", 0) or 0
            tokens_out += getattr(usage, "output_tokens", 0) or 0
            record.update(input_tokens=tokens_in, output_tokens=tokens_out)
        record["model"] = getattr(resp, "model", None) or model    # fallback có thể đổi model
        stop = getattr(resp, "stop_reason", None)
        if stop == "refusal":
            details = getattr(resp, "stop_details", None)
            record["raw_output"] = f"refusal: {getattr(details, 'category', None)}"
            return _finish(record, "error", "LLM_ERROR", started, clock)
        if stop == "max_tokens":
            record["raw_output"] = "max_tokens"
            return _finish(record, "invalid_output", "LLM_OUTPUT_INVALID", started, clock)
        content = list(getattr(resp, "content", None) or [])
        calls = [b for b in content if getattr(b, "type", None) == "tool_use"]
        if stop != "tool_use" or not calls:
            raw = next((b.text for b in content if getattr(b, "type", None) == "text"), None)
            break
        messages.append({"role": "assistant", "content": content})
        results = []
        for c in calls:
            if len(record["tool_calls"]) >= MAX_TOOL_CALLS:
                result, ms = {"error": f"Hết lượt gọi hàm ({MAX_TOOL_CALLS}). Trả kết quả cuối."}, 0
            else:
                result, ms = session.timed_call(c.name, c.input)
                record["tool_calls"].append(dict(name=c.name, arguments=c.input, result=result, ms=ms))
            results.append({"type": "tool_result", "tool_use_id": c.id,
                            "content": json.dumps(result, ensure_ascii=False), "is_error": "error" in result})
        messages.append({"role": "user", "content": results})    # mọi kết quả trong một lượt
    record["raw_output"] = raw
    if raw is None:
        return _finish(record, "invalid_output", "LLM_OUTPUT_INVALID", started, clock)

    error_code, proposal, validation = validate_output(session, raw)
    if proposal is not None:
        validation["unverified_numbers"] = unverified_numbers(
            proposal["explanation"], session.context(), [c["result"] for c in record["tool_calls"]],
            proposal)
    record.update(proposal=proposal, validation=validation)
    if error_code == "LLM_OUTPUT_INVALID":
        return _finish(record, "invalid_output", error_code, started, clock)
    if error_code == "NO_FEASIBLE_POINT":
        return _finish(record, "no_feasible_point", error_code, started, clock)
    return _finish(record, "succeeded", None, started, clock)
