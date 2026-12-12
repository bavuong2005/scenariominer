"""R47: mục tiêu bằng lời → ràng buộc. Client OpenAI giả, không gọi mạng."""
import json
from types import SimpleNamespace

import pytest
from scenariominer.param_assist import derived as d
from scenariominer.param_assist import llm
from scenariominer.param_assist.tools import AssistSession, NotEligibleError
from test_param_assist_derived import make_braking, make_logical, make_pedestrian


def tool_call(name, arguments, call_id="c1"):
    """Khối `tool_use` trong `content` của Messages API."""
    return SimpleNamespace(type="tool_use", id=call_id, name=name, input=dict(arguments))


def reply(content=None, calls=None, tokens=(100, 20), stop_reason=None, model="test-model"):
    """Phản hồi Messages API: có lời gọi hàm thì `stop_reason = tool_use`, không thì khối text."""
    blocks = list(calls or []) or [SimpleNamespace(type="text", text=content)]
    stop = stop_reason or ("tool_use" if calls else "end_turn")
    usage = SimpleNamespace(input_tokens=tokens[0], output_tokens=tokens[1])
    return SimpleNamespace(content=blocks, stop_reason=stop, stop_details=None, usage=usage, model=model)


def final(constraints, explanation="Đề xuất.", search_ranges=(), relax=None):
    body = dict(constraints=constraints, search_ranges=list(search_ranges), explanation=explanation)
    if relax is not None:
        body["relax"] = list(relax)
    return reply(json.dumps(body, ensure_ascii=False))


class FakeClient:
    """Trả lần lượt các phản hồi soạn sẵn; ghi lại từng lần gọi `beta.messages.create`."""

    def __init__(self, *responses):
        self.queue = list(responses)
        self.requests = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(json.loads(json.dumps(kwargs, default=lambda o: getattr(o, "__dict__", str(o)))))
        item = self.queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def run(logical, client, goal="Muốn cut-in gắt hơn, TTC lúc chen từ 1,5 đến 3 s", **kw):
    return llm.propose(logical, None, goal, client=client, model="test-model", **kw)


def test_succeeded_flow_previews_batch_without_narrowing_ranges():
    constraint = {"quantity": "ttc_at_lc_start", "min": 1.5, "max": 3.0}
    client = FakeClient(
        reply(calls=[tool_call("preview_batch", {"constraints": [constraint], "ranges": []})]),
        final([constraint], "Giữ TTC lúc chen 1,5–3 s."),
    )
    rec = run(make_logical(), client)
    assert rec["status"] == "succeeded" and rec["error_code"] is None
    assert rec["tool_calls"][0]["name"] == "preview_batch"
    assert rec["tool_calls"][0]["result"]["feasible_count"] > 0
    proposal = rec["proposal"]
    assert proposal["constraints"] == [constraint]
    # cách A: không đổi Min/Max, backend tự xem trước lô trên Min/Max hiện tại
    assert proposal["range_changes"] == []
    preview = proposal["batch_preview"]
    assert preview == rec["validation"]["batch_preview"]
    assert preview["enough"] and preview["target"] == "ttc_at_lc_start"
    assert sum(b["count"] for b in preview["distribution"]) == preview["feasible_count"]
    for ex in preview["examples"]:
        assert 1.5 - 1e-6 <= ex["ttc_at_lc_start"] <= 3.0 + 1e-6
    assert rec["validation"]["warnings"] == []
    assert rec["input_tokens"] == 200 and rec["output_tokens"] == 40
    assert rec["validation"]["unverified_numbers"] == []
    # lượt sau: nối nguyên content của assistant, rồi mọi tool_result trong một lượt user
    second = client.requests[1]
    assert [m["role"] for m in second["messages"][-2:]] == ["assistant", "user"]
    assert second["messages"][-1]["content"][0]["type"] == "tool_result"
    assert second["output_config"]["format"]["type"] == "json_schema"
    assert second["fallbacks"] == "default" and second["tool_choice"] == {"type": "auto"}


def test_request_context_has_no_log_or_identifiers():
    logical = make_pedestrian() | dict(scenario_id="scene-secret", event_id="ev-1", actor_id="track-42",
                                       ego_id="track-7", log_rel=[[1, 2]], log_t=[0.0])
    client = FakeClient(final([{"quantity": "min_ttc", "min": None, "max": 1.5}]))
    rec = run(logical, client, goal="Người đi bộ băng qua sát xe hơn")
    sent = json.dumps(client.requests[0]["messages"], ensure_ascii=False)
    for secret in ("scene-secret", "ev-1", "track-42", "track-7", "actor_path", "log_rel"):
        assert secret not in sent
    assert rec["request_context"]["event_type"] == "pedestrian_crossing"
    assert {p["key"] for p in rec["request_context"]["parameters"]} == {
        "ego_speed", "pedestrian_speed", "initial_distance"}


def test_schema_enums_follow_event_type():
    session = AssistSession(make_braking())
    enum = session.output_schema()["schema"]["properties"]["constraints"]["items"][
        "properties"]["quantity"]["enum"]
    assert "brake_decel" in enum and "min_ttc" in enum and "ttc_at_lc_start" not in enum
    names = [t["name"] for t in session.tool_schemas()]
    assert names == ["get_scenario_context", "compute_derived", "preview_batch"]
    assert session.context()["batch"]["size"] == 10


def test_unavailable_without_config(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("PARAM_LLM_MODEL", raising=False)
    rec = llm.propose(make_logical(), None, "cut-in gắt hơn")
    assert rec["status"] == "unavailable" and rec["error_code"] == "LLM_UNAVAILABLE"
    assert rec["request_context"] is not None


def test_goal_length_and_eligibility_are_checked_before_calling():
    with pytest.raises(ValueError):
        llm.propose(make_logical(), None, "x" * 501, client=FakeClient(), model="m")
    with pytest.raises(NotEligibleError):
        llm.propose(make_logical() | {"lc_duration_defaulted": True}, None, "gắt hơn",
                    client=FakeClient(), model="m")


def test_unknown_quantity_is_invalid_output():
    client = FakeClient(final([{"quantity": "brake_decel", "min": 4, "max": None}]))
    rec = run(make_logical(), client)
    assert rec["status"] == "invalid_output" and rec["error_code"] == "LLM_OUTPUT_INVALID"
    assert rec["proposal"] is None and rec["validation"]["errors"]


def test_non_json_output_is_invalid():
    rec = run(make_logical(), FakeClient(reply("Tôi nghĩ nên giảm khoảng cách.")))
    assert rec["error_code"] == "LLM_OUTPUT_INVALID" and rec["raw_output"].startswith("Tôi")


def test_impossible_constraint_reports_rejections():
    client = FakeClient(final([{"quantity": "ttc_at_lc_start", "min": 0.1, "max": 0.2}]))
    rec = run(make_logical(), client)
    assert rec["status"] == "no_feasible_point" and rec["error_code"] == "NO_FEASIBLE_POINT"
    assert rec["validation"]["batch_preview"]["feasible_count"] == 0
    assert sum(rec["validation"]["batch_preview"]["rejected_by_reason"].values()) > 0


def test_search_ranges_widen_domain_and_pass_v1():
    widen = [{"key": "ego_speed", "min": 20.0, "max": 30.0}]
    client = FakeClient(final([{"quantity": "ego_speed", "min": 25.0, "max": None},
                               {"quantity": "min_ttc", "min": None, "max": 3.0}], search_ranges=widen))
    rec = run(make_braking(), client, goal="Ego chạy nhanh hơn hẳn, xe trước phanh gấp")
    assert rec["status"] == "succeeded"
    assert rec["proposal"]["range_changes"] == [
        {"key": "ego_speed", "current_min": 12.0, "current_max": 18.0, "min": 20.0, "max": 30.0}]
    kept = rec["proposal"]["batch_preview"]["kept_ranges"]["ego_speed"]
    assert kept[0] >= 25.0 - 1e-3 and kept[1] <= 30.0 + 1e-3


def test_few_passing_candidates_warn_not_enough_for_batch():
    # TTC lúc chen trong một khe rất hẹp: có bộ đạt nhưng ít hơn lô 20 bộ
    client = FakeClient(final([{"quantity": "ttc_at_lc_start", "min": 2.9, "max": 2.92}]))
    rec = run(make_logical(), client, batch_size=20)
    assert rec["status"] == "succeeded"
    assert not rec["proposal"]["batch_preview"]["enough"]
    assert rec["validation"]["warnings"] == ["NOT_ENOUGH_FOR_BATCH"]


def test_search_ranges_rejected_by_v1():
    bad = [{"key": "pedestrian_speed", "min": 1.0, "max": 4.0}]      # vượt policy 3 m/s
    client = FakeClient(final([{"quantity": "min_ttc", "max": 2.0, "min": None}], search_ranges=bad))
    rec = run(make_pedestrian(), client, goal="Người đi bộ chạy qua")
    assert rec["error_code"] == "LLM_OUTPUT_INVALID"


def test_tool_budget_forces_final_answer():
    calls = [reply(calls=[tool_call("compute_derived", {"values": {"ego_speed": 18.0}}, f"c{i}")])
             for i in range(llm.MAX_TOOL_CALLS)]
    client = FakeClient(*calls, final([{"quantity": "min_ttc", "min": None, "max": 3.0}]))
    rec = run(make_logical(), client)
    assert len(rec["tool_calls"]) == llm.MAX_TOOL_CALLS
    assert client.requests[-1]["tool_choice"] == {"type": "none"}
    assert rec["status"] == "succeeded"


def test_tool_errors_go_back_to_llm_not_raise():
    client = FakeClient(
        reply(calls=[tool_call("compute_derived", {"values": {"speed_limit": 3}})]),
        final([{"quantity": "min_ttc", "min": None, "max": 3.0}]),
    )
    rec = run(make_logical(), client)
    assert "error" in rec["tool_calls"][0]["result"]
    assert rec["status"] == "succeeded"


def test_provider_error_and_timeout():
    class APITimeoutError(Exception):
        pass

    rec = run(make_logical(), FakeClient(RuntimeError("rate limit")))
    assert rec["status"] == "error" and rec["error_code"] == "LLM_ERROR"
    rec = run(make_logical(), FakeClient(APITimeoutError("slow")))
    assert rec["status"] == "timeout" and rec["error_code"] == "LLM_TIMEOUT"


def test_total_time_limit():
    ticks = iter([0.0, 0.0, 50.0, 50.0, 50.0])
    client = FakeClient(reply(calls=[tool_call("get_scenario_context", {})]))
    rec = run(make_logical(), client, clock=lambda: next(ticks))
    assert rec["error_code"] == "LLM_TIMEOUT"


def test_unverified_numbers_flags_invented_values():
    context = {"ttc": 3.1, "gap": 15.5, "count": 135}
    text = "TTC đo được 3,1 s, khoảng hở 15,5 m, còn 135 bộ, khoảng 4 tham số; TTC sẽ giảm còn 0,73 s."
    assert llm.unverified_numbers(text, context) == ["0,73"]
    assert llm.unverified_numbers("Giảm từ 3,10 s", {"x": 3.1}) == []
    assert llm.unverified_numbers("có 4.096 bộ", {"total": 4096}) == []
    assert llm.unverified_numbers("theo R46 và ttc_at_lc_start", {}) == []


def test_placeholder_key_counts_as_missing(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-your-key-here")
    monkeypatch.delenv("PARAM_LLM_MODEL", raising=False)
    assert llm.config_from_env() == (None, "claude-opus-5-5")
    rec = llm.propose(make_logical(), None, "cut-in gắt hơn")
    assert rec["error_code"] == "LLM_UNAVAILABLE"
    assert llm.check_connection()["ok"] is False


def test_check_connection_uses_models_retrieve():
    client = SimpleNamespace(models=SimpleNamespace(retrieve=lambda name: SimpleNamespace(id=name)))
    out = llm.check_connection(client=client, model="gpt-test")
    assert out["ok"] is True and out["model"] == "gpt-test"

    def missing(name):
        raise RuntimeError("model not found")

    bad = SimpleNamespace(models=SimpleNamespace(retrieve=missing))
    out = llm.check_connection(client=bad, model="gpt-nope")
    assert out["ok"] is False and "not found" in out["error"]


def test_claude_tool_and_output_schemas():
    session = AssistSession(make_logical())
    tools = session.tool_schemas()
    assert [t["name"] for t in tools] == ["get_scenario_context", "compute_derived", "preview_batch"]
    assert all(t["strict"] and t["input_schema"]["additionalProperties"] is False for t in tools)
    fmt = session.output_schema()
    assert fmt["type"] == "json_schema" and fmt["schema"]["additionalProperties"] is False


def test_refusal_is_reported_as_error():
    rec = run(make_logical(), FakeClient(reply("x", stop_reason="refusal")))
    assert rec["status"] == "error" and rec["error_code"] == "LLM_ERROR"
    assert rec["raw_output"].startswith("refusal")


def test_max_tokens_is_invalid_output():
    rec = run(make_logical(), FakeClient(reply('{"constraints": [', stop_reason="max_tokens")))
    assert rec["error_code"] == "LLM_OUTPUT_INVALID"


def test_record_keeps_model_that_answered():
    rec = run(make_logical(), FakeClient(final([{"quantity": "min_ttc", "min": None, "max": 3.0}])))
    assert rec["provider"] == "anthropic" and rec["model"] == "test-model"


def test_percentages_match_ratios():
    pv = {"yield": 0.037, "share": 0.5}
    assert llm.unverified_numbers("đạt 3.7% và 50 % bộ", pv) == []
    assert llm.unverified_numbers("đạt 4,2% bộ", pv) == ["4,2"]



def test_relax_in_output_reaches_preview():
    overtake = [{"quantity": "gap_at_lc_start", "min": None, "max": 0.0}]
    widen = [{"key": "ego_speed", "min": 16.0, "max": 30.0}]   # trần V1 30 m/s
    client = FakeClient(final(overtake, search_ranges=widen, relax=["ACTOR_NOT_AHEAD", "NOT_CUT_IN_THW"]))
    rec = run(make_logical(), client, goal="tạo các ca ego vượt lên trước khi xe chen kịp chen")
    assert rec["status"] == "succeeded"
    assert rec["proposal"]["relax"] == ["ACTOR_NOT_AHEAD", "NOT_CUT_IN_THW"]
    assert rec["proposal"]["batch_preview"]["relax"] == ["ACTOR_NOT_AHEAD", "NOT_CUT_IN_THW"]
    # cùng câu nhưng không bỏ điều kiện thì không còn bộ nào
    rec2 = run(make_logical(), FakeClient(final(overtake, search_ranges=widen)))
    assert rec2["error_code"] == "NO_FEASIBLE_POINT"


def test_relax_with_hard_condition_is_invalid():
    client = FakeClient(final([{"quantity": "min_ttc", "min": None, "max": 3.0}], relax=["CONCRETE_INVALID"]))
    rec = run(make_logical(), client)
    assert rec["error_code"] == "LLM_OUTPUT_INVALID"


def test_relax_field_only_for_types_with_relaxable_conditions():
    cut = AssistSession(make_logical())
    ped = AssistSession(make_pedestrian())
    assert "relax" in cut.output_schema()["schema"]["required"]
    assert "relax" not in ped.output_schema()["schema"]["properties"]
    assert [c["code"] for c in cut.context()["relaxable_conditions"]] == list(cut.relaxable)
    assert ped.context()["relaxable_conditions"] == []


def test_widening_beyond_v1_log_anchor_is_rejected():
    # ego đo 20 m/s: V1 cho phép tối đa min(max(2×20, 20+5), policy 30) = 30 m/s
    session = AssistSession(make_logical())
    ego = next(p for p in session.context()["parameters"] if p["key"] == "ego_speed")
    assert (ego["allowed_min"], ego["allowed_max"]) == (0.0, 30.0)
    too_far = [{"key": "ego_speed", "min": 16.0, "max": 35.0}]
    rec = run(make_logical(), FakeClient(final([{"quantity": "min_ttc", "min": None, "max": 3.0}], search_ranges=too_far)))
    assert rec["error_code"] == "LLM_OUTPUT_INVALID"
    assert any("bám log" in e for e in rec["validation"]["errors"])
    within = [{"key": "ego_speed", "min": 16.0, "max": 30.0}]
    rec = run(make_logical(), FakeClient(final([{"quantity": "min_ttc", "min": None, "max": 3.0}], search_ranges=within)))
    assert rec["status"] == "succeeded"


def test_unchanged_legacy_ranges_do_not_block_proposals():
    # Min/Max lưu từ trước V1 (rộng hơn giới hạn bám log) không làm hỏng đề xuất không nới khóa đó
    params = d.default_parameters(make_logical())
    for p in params:
        if p["key"] == "actor_speed":
            p["range_max"] = 31.0          # vượt trần V1 30 m/s, lưu từ trước khi có V1
    client = FakeClient(final([{"quantity": "min_ttc", "min": None, "max": 3.0}]))
    rec = llm.propose(make_logical(), params, "gắt hơn", client=client, model="test-model")
    assert rec["status"] in ("succeeded", "no_feasible_point")
