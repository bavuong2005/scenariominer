from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from scenariominer import main, worker
from scenariominer.pipeline_core import carla_review


def test_run_defaults_to_no_preflight(monkeypatch):
    monkeypatch.setattr(main, "MOCK_PIPELINE", False)
    monkeypatch.setattr(main, "CARLA_REVIEW_ENABLED", False)
    monkeypatch.setattr(main.process_run, "delay", lambda *_: SimpleNamespace(id="job"))
    with TestClient(main.app) as client:
        response = client.post("/api/v1/runs", headers={"Authorization": "Bearer demo-engineer"}, json={
            "name": "no preflight", "dataset": "av2_val", "event_types": ["cut_in"],
        })
    assert response.status_code == 202
    assert response.json()["town05_validation_mode"] == "disabled"


def test_disabled_worker_skips_admission(monkeypatch):
    from scenariominer.db import SessionLocal
    from scenariominer.models import Run
    from scenariominer.pipeline import PipelineResult

    monkeypatch.setattr(worker, "get_pipeline", lambda _: SimpleNamespace(run=lambda **_: PipelineResult(1, [])))
    monkeypatch.setattr(worker, "admit_town05", lambda *_: pytest.fail("admission was called"))
    from uuid import uuid4
    with SessionLocal() as db:
        run = Run(code="RUN-" + uuid4().hex[:8], name="test", dataset="av2_val", event_types=["cut_in"],
                  is_mock=False, town05_validation_mode="disabled")
        db.add(run)
        db.commit()
        run_id = run.id
    worker.process_run(run_id)
    with SessionLocal() as db:
        assert db.get(Run, run_id).status == "succeeded"


@pytest.mark.parametrize("code,marker,expected", [
    ("TOWN05_PLACEMENT_FAILED", False, 2),
    ("TOWN05_PLACEMENT_FAILED", True, 1),
    ("TOWN05_RENDER_FAILED", False, 1),
])
def test_fallback_only_after_safe_placement_failure(monkeypatch, tmp_path, code, marker, expected):
    calls = []

    def render(*args, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            if marker:
                (tmp_path / "recovery_required").touch()
            raise carla_review.CarlaReviewError("failed", code=code)

    monkeypatch.setattr(carla_review, "_render_carla_once", render)
    if expected == 1:
        with pytest.raises(carla_review.CarlaReviewError):
            carla_review.render_carla(tmp_path / "x", tmp_path / "r", 1, tmp_path, allow_fallback=True)
    else:
        carla_review.render_carla(tmp_path / "x", tmp_path / "r", 1, tmp_path, allow_fallback=True)
        assert calls[1]["source_road"] is True
    assert len(calls) == expected
