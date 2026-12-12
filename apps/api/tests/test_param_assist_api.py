"""API tích hợp gợi ý tham số: lô có ràng buộc (R46 cách A) và POST/GET parameter-assist (R47)."""
import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from scenariominer import main
from scenariominer.config import STORAGE_ROOT
from scenariominer.db import SessionLocal, ensure_schema
from scenariominer.models import Event, Run, Scenario
from scenariominer.param_assist import derived as d
from scenariominer.param_assist import llm
from test_param_assist_derived import make_logical
from test_param_assist_llm import FakeClient, final, reply, tool_call

ENGINEER = {"Authorization": "Bearer demo-engineer"}
REVIEWER = {"Authorization": "Bearer demo-reviewer"}
TTC_GOAL = [{"quantity": "ttc_at_lc_start", "min": 1.5, "max": 3.0}]


@pytest.fixture(autouse=True)
def schema():
    ensure_schema()
    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)


@pytest.fixture
def no_queue(monkeypatch):
    sent = []
    monkeypatch.setattr(main.process_scenario_variant, "delay", lambda job_id: sent.append(job_id))
    return sent


def _source(logical=None, status="draft") -> str:
    logical = logical or make_logical()
    db = SessionLocal()
    run = Run(code=f"RUN-{uuid4().hex[:8].upper()}", name="assist", dataset="av2_val", max_scenes=1,
              event_types=[logical["event_type"]], status="succeeded", step="done", progress=100, is_mock=False)
    db.add(run)
    db.flush()
    event = Event(code=f"EVT-{uuid4().hex[:8].upper()}", run_id=run.id, event_type=logical["event_type"],
                  scene_id="scene-1", start_time=2.0, end_time=4.0)
    db.add(event)
    db.flush()
    scenario_id = str(uuid4())
    directory = Path("scenarios") / scenario_id
    (STORAGE_ROOT / directory).mkdir(parents=True, exist_ok=True)
    xosc_key = (directory / "scenario.xosc").as_posix()
    (STORAGE_ROOT / xosc_key).write_text("SOURCE", encoding="utf-8")
    (STORAGE_ROOT / directory / "logical.json").write_text(json.dumps(logical), encoding="utf-8")
    db.add(Scenario(id=scenario_id, code=f"SCN-{uuid4().hex[:8].upper()}", event_id=event.id, run_id=run.id,
                    parameters=d.default_parameters(logical), tags=[], xosc_key=xosc_key, status=status,
                    xodr_key=(directory / "straight_road.xodr").as_posix()))
    db.commit()
    db.close()
    return scenario_id


# ---------------------------------------------------------------- lô có ràng buộc

def test_constrained_batch_selects_only_passing_values(no_queue):
    sid = _source()
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER,
                        json={"count": 10, "constraints": TTC_GOAL})
    assert r.status_code == 202, r.text
    body = r.json()
    assert body["selection"]["target"] == "ttc_at_lc_start" and body["selection"]["enough"]
    assert body["accepted_count"] == 10 == len(no_queue)
    for job in body["jobs"]:
        ttc = d.evaluate(make_logical(), job["values"])["ttc_at_lc_start"]
        assert 1.5 - 1e-6 <= ttc <= 3.0 + 1e-6


def test_batch_without_constraints_selects_by_criticality(no_queue):
    # R51: không ràng buộc thì chọn theo mức nguy hiểm, lưu batch_id và mức dự đoán trên job.
    sid = _source()
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER, json={"count": 10})
        assert r.status_code == 202, r.text
        body = r.json()
        assert body["selection"]["mode"] == "criticality"
        assert body["accepted_count"] == 10 == len(no_queue)
        assert body["message"] == "Tạo được 10/10 biến thể từ kịch bản gốc."
        assert {s["level"]: s["selected"] for s in body["selection"]["strata"]} == {
            "va_cham": 3, "nghiem_trong": 3, "nhe": 2, "khong": 2}
        for job in body["jobs"]:
            assert job["predicted_level"] == d.evaluate(make_logical(), job["values"])["predicted_conflict"]
        polled = client.get(f"/api/v1/scenario-variants/{body['jobs'][0]['id']}", headers=ENGINEER).json()
    assert polled["batch_id"] == body["batch_id"]
    assert polled["selection"]["mode"] == "criticality"
    assert polled["selection"]["predicted_level"] == body["jobs"][0]["predicted_level"]


def test_criticality_batch_accepts_any_count_in_bounds(no_queue):
    sid = _source()
    with TestClient(main.app) as client:
        small = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER, json={"count": 2})
        big = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER, json={"count": 51})
    assert small.status_code == 202 and small.json()["accepted_count"] == 2
    assert big.status_code == 422


def test_criticality_batch_shortfall_only_reports(no_queue, monkeypatch):
    # Thiếu ứng viên không phải lỗi: 202, chỉ thông báo số tạo được.
    from scenariominer.param_assist import criticality

    real = criticality.select_by_criticality

    def short(logical, parameters, count, **kwargs):
        out = real(logical, parameters, count, **kwargs)
        out["selected"], out["enough"] = out["selected"][:8], False
        return out

    monkeypatch.setattr(criticality, "select_by_criticality", short)
    sid = _source()
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER, json={"count": 10})
    assert r.status_code == 202
    assert r.json()["accepted_count"] == 8 == len(no_queue)
    assert r.json()["message"] == "Tạo được 8/10 biến thể từ kịch bản gốc."
    assert r.json()["selection"]["enough"] is False


def test_criticality_batch_with_no_candidate_is_not_an_error(no_queue, monkeypatch):
    from scenariominer.param_assist import criticality

    monkeypatch.setattr(criticality, "select_by_criticality", lambda *a, **k: {
        "mode": "criticality", "model_version": "x", "selection_version": "x", "requested": 10,
        "enough": False, "selected": [], "strata": []})
    sid = _source()
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER, json={"count": 10})
    assert r.status_code == 202 and r.json()["accepted_count"] == 0 and no_queue == []
    assert r.json()["message"] == "Tạo được 0/10 biến thể từ kịch bản gốc."


def test_criticality_batch_avoids_existing_variants(no_queue):
    sid = _source()
    with TestClient(main.app) as client:
        first = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER, json={"count": 10}).json()
        second = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER, json={"count": 10}).json()
    assert first["batch_id"] != second["batch_id"]
    seen = {tuple(sorted(j["values"].items())) for j in first["jobs"]}
    assert not seen & {tuple(sorted(j["values"].items())) for j in second["jobs"]}


def test_constrained_batch_keeps_five_to_ten(no_queue):
    sid = _source()
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER,
                        json={"count": 20, "constraints": TTC_GOAL})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "VARIANT_BATCH_INVALID"


def test_constrained_batch_rejects_unknown_quantity_and_hard_relax(no_queue):
    sid = _source()
    with TestClient(main.app) as client:
        bad_q = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER,
                            json={"count": 5, "constraints": [{"quantity": "brake_decel", "min": 3}]})
        bad_r = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER,
                            json={"count": 5, "constraints": TTC_GOAL, "relax": ["CONCRETE_INVALID"]})
    assert bad_q.status_code == 422 and bad_q.json()["detail"]["code"] == "VARIANT_BATCH_INVALID"
    assert bad_r.status_code == 422
    assert no_queue == []


def test_constrained_batch_reports_shortfall(no_queue):
    sid = _source()
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER,
                        json={"count": 5, "constraints": [{"quantity": "ttc_at_lc_start", "min": 0.1, "max": 0.2}]})
    assert r.status_code == 202
    assert r.json()["accepted_count"] == 0 and r.json()["selection"]["enough"] is False


# ---------------------------------------------------------------- parameter-assist

@pytest.fixture
def fake_llm(monkeypatch):
    def install(*responses):
        client = FakeClient(*responses)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-only")
        monkeypatch.setattr(llm, "_default_client", lambda api_key: client)
        return client
    return install


def test_assist_returns_and_stores_proposal(fake_llm):
    sid = _source()
    fake_llm(reply(calls=[tool_call("preview_batch", {"constraints": TTC_GOAL, "ranges": [], "relax": []})]),
             final(TTC_GOAL, "Giữ TTC lúc chen 1,5–3 s."))
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/parameter-assist", headers=ENGINEER,
                        json={"prompt": "cut-in gắt hơn, TTC lúc chen 1,5–3 s"})
        history = client.get(f"/api/v1/scenarios/{sid}/parameter-assist", headers=REVIEWER)
    assert r.status_code == 200, r.text
    rec = r.json()
    assert rec["status"] == "succeeded" and rec["provider"] == "anthropic"
    assert rec["proposal"]["constraints"] == TTC_GOAL and rec["proposal"]["batch_preview"]["enough"]
    assert rec["requested_by"] and rec["tool_calls"][0]["name"] == "preview_batch"
    assert history.status_code == 200 and [h["id"] for h in history.json()] == [rec["id"]]


def test_assist_error_is_stored_with_200(fake_llm):
    sid = _source()
    fake_llm(RuntimeError("overloaded"))
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/parameter-assist", headers=ENGINEER, json={"prompt": "gắt hơn"})
    assert r.status_code == 200 and r.json()["error_code"] == "LLM_ERROR"


def test_assist_unavailable_without_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    sid = _source()
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/parameter-assist", headers=ENGINEER, json={"prompt": "gắt hơn"})
    assert r.status_code == 200 and r.json()["error_code"] == "LLM_UNAVAILABLE"


def test_assist_guards(fake_llm):
    fake_llm()
    sid = _source()
    not_eligible = _source(make_logical() | {"lc_duration_defaulted": True})
    submitted = _source(status="submitted")
    with TestClient(main.app) as client:
        assert client.post(f"/api/v1/scenarios/{sid}/parameter-assist", headers=REVIEWER,
                           json={"prompt": "gắt hơn"}).status_code == 403
        assert client.post(f"/api/v1/scenarios/{sid}/parameter-assist", headers=ENGINEER,
                           json={"prompt": "x" * 501}).status_code == 422
        r = client.post(f"/api/v1/scenarios/{not_eligible}/parameter-assist", headers=ENGINEER,
                        json={"prompt": "gắt hơn"})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "PARAMETER_ASSIST_NOT_ELIGIBLE"
        assert client.post(f"/api/v1/scenarios/{submitted}/parameter-assist", headers=ENGINEER,
                           json={"prompt": "gắt hơn"}).status_code == 409


# ---------------------------------------------------------------- gợi ý rồi chọn (R52)

def test_suggest_returns_criticality_suggestions_without_jobs(no_queue):
    sid = _source()
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/variants/suggest", headers=ENGINEER, json={"count": 10})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mode"] == "criticality" and len(body["suggestions"]) == 10
    assert no_queue == []
    for item in body["suggestions"]:
        assert item["predicted_level"] == d.evaluate(make_logical(), item["values"])["predicted_conflict"]


def test_suggest_with_constraints_returns_target_value(no_queue):
    sid = _source()
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/variants/suggest", headers=ENGINEER,
                        json={"count": 3, "constraints": TTC_GOAL})
        too_many = client.post(f"/api/v1/scenarios/{sid}/variants/suggest", headers=ENGINEER,
                               json={"count": 11, "constraints": TTC_GOAL})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mode"] == "constrained" and len(body["suggestions"]) == 3 and no_queue == []
    for item in body["suggestions"]:
        assert 1.5 - 1e-6 <= item["target_value"] <= 3.0 + 1e-6
    assert too_many.status_code == 422


def test_suggest_requires_engineer():
    sid = _source()
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/variants/suggest", headers=REVIEWER, json={"count": 5})
    assert r.status_code == 403


def test_picked_items_are_rechecked_and_enqueued(no_queue):
    sid = _source()
    with TestClient(main.app) as client:
        picks = client.post(f"/api/v1/scenarios/{sid}/variants/suggest", headers=ENGINEER,
                            json={"count": 4}).json()["suggestions"]
        bad = {k: -1e6 for k in picks[0]["values"]}
        r = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER,
                        json={"items": [{"values": p["values"]} for p in picks[:3]] + [{"values": bad}]})
        assert r.status_code == 202, r.text
        body = r.json()
        assert body["requested"] == 4 and body["accepted_count"] == 3 == len(no_queue)
        assert body["rejected"][0]["reason"] == "OUT_OF_RANGE"
        assert body["message"] == "Tạo được 3/4 biến thể từ kịch bản gốc."
        polled = client.get(f"/api/v1/scenario-variants/{body['jobs'][0]['id']}", headers=ENGINEER).json()
    assert polled["selection"]["mode"] == "picked"
    assert polled["selection"]["predicted_level"] == picks[0]["predicted_level"]


def test_picked_items_input_errors(no_queue):
    sid = _source()
    keys = list(d.observed_values(make_logical()))
    full = dict(d.observed_values(make_logical()))
    with TestClient(main.app) as client:
        def post(payload):
            return client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER, json=payload)

        empty = post({"items": []})
        with_count = post({"count": 3, "items": [{"values": full}]})
        missing = post({"items": [{"values": {keys[0]: full[keys[0]]}}]})
    assert empty.status_code == 422 and empty.json()["detail"]["code"] == "VARIANT_BATCH_INVALID"
    assert with_count.status_code == 422 and with_count.json()["detail"]["code"] == "VARIANT_BATCH_INVALID"
    assert missing.status_code == 422 and missing.json()["detail"]["code"] == "VARIANT_PARAMETERS_INCOMPLETE"
    assert no_queue == []
