"""Luật nới lỏng + ML (R1a, R25a): luật nới tìm ca nghi ngờ, model quyết định."""
import json
import math
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from scenariominer import main, worker
from scenariominer.config import STORAGE_ROOT
from scenariominer.db import SessionLocal, ensure_schema
from scenariominer.models import Event, Run
from scenariominer.pipeline import PipelineError, RealPipeline
from scenariominer.pipeline_core import EVENT_TYPES
from scenariominer.pipeline_core.candidate_filter import (
    LOOSE_CFG,
    ML_DETECTOR_NAME,
    CandidateModel,
    CandidateModelError,
    candidate_features,
    loose_cfg,
)
from scenariominer.pipeline_core.detect import DETECTOR_CFG, process_scenario

REPO = Path(__file__).resolve().parents[3]
MODEL_DIR = REPO / "models" / "event_filter"
AV2_ROOT = Path(__file__).resolve().parent / "fixtures" / "av2"
ENGINEER = {"Authorization": "Bearer demo-engineer"}
TYPES = ["cut_in", "hard_braking", "pedestrian_crossing"]


def write_model(tmp_path, threshold=0.0) -> Path:
    """Model thật của repo, đổi ngưỡng để giữ hết (0) hoặc loại hết (1)."""
    meta = json.loads((MODEL_DIR / "meta.json").read_text(encoding="utf-8"))
    meta["thresholds"] = {t: threshold for t in meta["types"]}
    meta["version"] = "test-1"
    (tmp_path / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    for i in range(meta["n_models"]):
        (tmp_path / f"model_{i}.json").write_bytes((MODEL_DIR / f"model_{i}.json").read_bytes())
    return tmp_path


def make_pipeline(model_path=None):
    p = RealPipeline(av2_root=AV2_ROOT, candidate_model_path=model_path)
    p.esmini = None
    return p


def run(pipeline, **kw):
    args = dict(run_id="r1", dataset="av2_val", dataset_path=None, max_scenes=5, event_types=TYPES,
                progress=lambda *_: None)
    args.update(kw)
    return pipeline.run(**args)


def loose_scene():
    return process_scenario(next((AV2_ROOT / "val").iterdir()), loose_cfg(DETECTOR_CFG), EVENT_TYPES, lane_filter=False)


# --- luật nới và đặc trưng -------------------------------------------------------------------------
def test_loose_thresholds_exist_in_the_detector():
    assert set(LOOSE_CFG) <= set(DETECTOR_CFG)


def test_loose_pass_finds_at_least_what_the_rules_find():
    strict = process_scenario(next((AV2_ROOT / "val").iterdir()), DETECTOR_CFG, EVENT_TYPES)
    loose = {(e["event_type"], str(e["actor_id"])) for e in loose_scene().events}
    assert strict.events and {(e["event_type"], str(e["actor_id"])) for e in strict.events} <= loose


def test_features_match_the_model_and_hold_no_labeling_info():
    names = set(json.loads((MODEL_DIR / "meta.json").read_text(encoding="utf-8"))["features"])
    assert "ev_part" not in names                     # từng làm model đoán theo người gán nhãn
    sr = loose_scene()
    for ev in sr.events:
        f = candidate_features({**ev, "part": 4}, sr.trk, sr.mp)
        assert "ev_part" not in f and all(math.isfinite(v) for v in f.values())
        assert len(set(f) & names) > 15


# --- nạp model -------------------------------------------------------------------------------------
def test_missing_or_broken_model_rejected(tmp_path):
    with pytest.raises(CandidateModelError, match="Chưa có file"):
        CandidateModel.load(tmp_path / "missing")
    d = write_model(tmp_path)
    (d / "model_1.json").write_text("hỏng", encoding="utf-8")
    with pytest.raises(CandidateModelError) as exc:
        CandidateModel.load(d)
    assert str(tmp_path) not in str(exc.value)        # không lộ path (R27)
    (d / "meta.json").write_text("{}", encoding="utf-8")
    with pytest.raises(CandidateModelError):
        CandidateModel.load(d)


def test_repo_model_covers_all_types_and_scores_are_probabilities():
    m = CandidateModel.load(MODEL_DIR)
    m.require(EVENT_TYPES)
    sr = loose_scene()
    ps = [m.score(e["event_type"], candidate_features(e, sr.trk, sr.mp)) for e in sr.events]
    assert ps and all(0.0 <= p <= 1.0 for p in ps)
    assert 0.0 <= m.score("cut_out", {}) <= 1.0       # thiếu mọi đặc trưng vẫn chấm được
    with pytest.raises(CandidateModelError, match="wrong_way"):
        m.require(["wrong_way"])


# --- pipeline --------------------------------------------------------------------------------------
def test_rule_pipeline_unchanged():
    result = run(make_pipeline())
    assert result.ml_rejected is None and result.events
    assert all(e.confidence is None and e.detector_name == "av2-rule-detector" for e in result.events)
    assert all(e.detector_config["BRAKE_THR"] == -3.0 for e in result.events)


def test_ml_pipeline_keeps_candidates_above_threshold(tmp_path):
    result = run(make_pipeline(write_model(tmp_path)), detector_baseline="rule_ml")
    assert result.ml_rejected == 0 and len(result.events) >= len(run(make_pipeline()).events)
    for e in result.events:
        assert e.detector_name == ML_DETECTOR_NAME and e.detector_version.endswith("+ml.test-1")
        assert 0 <= e.confidence <= 1 and e.detector_config["ml"]["threshold"] == 0
        assert e.detector_config["BRAKE_THR"] == LOOSE_CFG["BRAKE_THR"]
        assert len(e.detector_version) <= 40


def test_ml_pipeline_rejects_below_threshold(tmp_path):
    result = run(make_pipeline(write_model(tmp_path, 1.0)), detector_baseline="rule_ml")
    assert result.events == [] and result.ml_rejected >= 3


def test_ml_pipeline_without_model_fails_clearly(tmp_path):
    with pytest.raises(PipelineError, match="Chưa có model"):
        run(make_pipeline(None), detector_baseline="rule_ml")
    with pytest.raises(PipelineError, match="Chưa có file"):
        run(make_pipeline(tmp_path), detector_baseline="rule_ml")


# --- worker + API ----------------------------------------------------------------------------------
@pytest.fixture
def db_ready():
    ensure_schema()
    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)


def test_worker_stores_ml_results(db_ready, tmp_path, monkeypatch):
    model = write_model(tmp_path, 1.0)
    monkeypatch.setattr(worker, "get_pipeline", lambda is_mock: make_pipeline(model))
    from uuid import uuid4
    db = SessionLocal()
    r = Run(code=f"RUN-{uuid4().hex[:8].upper()}", name="ml", dataset="av2_val", max_scenes=5,
            event_types=["hard_braking"], is_mock=False, detector_baseline="rule_ml")
    db.add(r)
    db.commit()
    worker.process_run(r.id)
    db.close()
    db = SessionLocal()
    r = db.get(Run, r.id)
    assert r.status == "succeeded" and r.event_count == 0 and r.ml_rejected_count >= 1
    assert db.query(Event).filter_by(run_id=r.id).count() == 0
    db.close()


def test_api_uses_rules_and_blocks_ml_without_model(db_ready, monkeypatch):
    monkeypatch.setattr(main, "CANDIDATE_MODEL_PATH", None)
    monkeypatch.setattr(main.process_run, "delay", lambda run_id: type("J", (), {"id": "job"})())
    body = {"name": "x", "dataset": "av2_val", "max_scenes": 5, "event_types": ["cut_in"]}
    with TestClient(main.app) as client:
        assert client.get("/health").json()["candidate_model_available"] is False
        r = client.post("/api/v1/runs", headers=ENGINEER, json=body)
        assert r.status_code == 202 and r.json()["detector_baseline"] == "rule"
        r = client.post("/api/v1/runs", headers=ENGINEER, json={**body, "detector_baseline": "rule_ml"})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "ML_MODEL_UNAVAILABLE"
        r = client.post("/api/v1/runs", headers=ENGINEER, json={**body, "detector_baseline": "xgb"})
        assert r.status_code == 422


def test_api_defaults_to_ml_when_model_present(db_ready, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "CANDIDATE_MODEL_PATH", write_model(tmp_path))
    monkeypatch.setattr(main, "MOCK_PIPELINE", False)
    monkeypatch.setattr(main.process_run, "delay", lambda run_id: type("J", (), {"id": "job"})())
    with TestClient(main.app) as client:
        assert client.get("/health").json()["candidate_model_available"] is True
        body = {"name": "x", "dataset": "av2_val", "max_scenes": 5, "event_types": ["cut_in"]}
        got = [client.post("/api/v1/runs", headers=ENGINEER, json={**body, **extra}).json()["detector_baseline"]
               for extra in ({}, {"detector_baseline": "rule_ml"}, {"detector_baseline": "rule"})]
        assert got == ["rule_ml", "rule_ml", "rule"]
        monkeypatch.setattr(main, "MOCK_PIPELINE", True)       # mock không gọi detector thật
        r = client.post("/api/v1/runs", headers=ENGINEER, json=body)
    assert r.status_code == 202 and r.json()["detector_baseline"] == "rule"
