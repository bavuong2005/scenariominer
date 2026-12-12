"""Variant jobs stay consistent when enqueue fails or the worker stops mid-write."""
import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from scenariominer import main, worker
from scenariominer.config import STORAGE_ROOT
from scenariominer.db import SessionLocal, ensure_schema
from scenariominer.models import Event, Run, Scenario, ScenarioVariantJob
from scenariominer.pipeline_core.generate import Generated, SimulationOutcome

ENGINEER = {"Authorization": "Bearer demo-engineer"}
LOGICAL = {
    "event_type": "hard_braking", "duration": 8.0, "t_event": 2.0,
    "brake_v_start": 15.0, "brake_v_end": 5.0, "brake_decel": 5.0,
    "actor_v1": 5.0, "event_dur": 2.0,
}
VALUES = {"start_time": 2.0, "speed_before": 15.0, "speed_after": 5.0, "brake_duration": 2.0}
PARAMS = [
    {"key": "start_time", "label": "Thời điểm bắt đầu phanh", "unit": "s",
     "observed": 2.0, "range_min": 1.6, "range_max": 2.4},
    {"key": "speed_before", "label": "Tốc độ trước phanh", "unit": "m/s",
     "observed": 15.0, "range_min": 12.0, "range_max": 18.0},
    {"key": "speed_after", "label": "Tốc độ sau phanh", "unit": "m/s",
     "observed": 5.0, "range_min": 4.0, "range_max": 6.0},
    {"key": "brake_duration", "label": "Thời gian phanh", "unit": "s",
     "observed": 2.0, "range_min": 1.6, "range_max": 2.4},
]


@pytest.fixture(autouse=True)
def schema():
    ensure_schema()
    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)


def _draft_source() -> str:
    db = SessionLocal()
    run = Run(code=f"RUN-{uuid4().hex[:8].upper()}", name="variant", dataset="av2_val",
              max_scenes=1, event_types=["hard_braking"], status="succeeded", step="done",
              progress=100, is_mock=False)
    db.add(run)
    db.flush()
    event = Event(code=f"EVT-{uuid4().hex[:8].upper()}", run_id=run.id, event_type="hard_braking",
                  scene_id="scene-1", start_time=2.0, end_time=4.0)
    db.add(event)
    db.flush()
    scenario_id = str(uuid4())
    directory = Path("scenarios") / scenario_id
    (STORAGE_ROOT / directory).mkdir(parents=True, exist_ok=True)
    xosc_key = (directory / "scenario.xosc").as_posix()
    (STORAGE_ROOT / xosc_key).write_text("SOURCE", encoding="utf-8")
    (STORAGE_ROOT / directory / "logical.json").write_text(json.dumps(LOGICAL), encoding="utf-8")
    scenario = Scenario(id=scenario_id, code=f"SCN-{uuid4().hex[:8].upper()}", event_id=event.id,
                        run_id=run.id, parameters=PARAMS, tags=["phanh_gap"], xosc_key=xosc_key,
                        xodr_key=(directory / "straight_road.xodr").as_posix())
    db.add(scenario)
    db.commit()
    db.close()
    return scenario_id


def _job(source_id: str, status: str = "queued") -> str:
    db = SessionLocal()
    job = ScenarioVariantJob(source_scenario_id=source_id, requested_by="demo-engineer",
                             values=VALUES, status=status)
    db.add(job)
    db.commit()
    job_id = job.id
    db.close()
    return job_id


def _fake_generated(logical, esmini):
    return Generated(xosc="<OpenSCENARIO/>", xodr="<OpenDRIVE/>",
                     simulation=SimulationOutcome(xml_status="valid", sim_status="passed"))


def _must_not_generate(*_args, **_kwargs):
    raise AssertionError("generated")


def test_worker_rejects_source_that_left_draft_before_start(monkeypatch):
    source_id = _draft_source()
    db = SessionLocal()
    db.get(Scenario, source_id).status = "submitted"
    db.commit()
    db.close()
    monkeypatch.setattr(worker, "generate_and_simulate", _must_not_generate)
    job_id = _job(source_id)
    worker.process_scenario_variant(job_id)
    db = SessionLocal()
    job = db.get(ScenarioVariantJob, job_id)
    assert job.status == "failed"
    assert "bản nháp" in job.error
    assert db.query(Scenario).filter(Scenario.parent_scenario_id == source_id).count() == 0
    assert (STORAGE_ROOT / db.get(Scenario, source_id).xosc_key).read_text(encoding="utf-8") == "SOURCE"
    db.close()


def test_worker_does_not_restart_a_claimed_job(monkeypatch):
    source_id = _draft_source()
    job_id = _job(source_id, status="running")
    monkeypatch.setattr(worker, "generate_and_simulate", _must_not_generate)
    worker.process_scenario_variant(job_id)
    db = SessionLocal()
    assert db.get(ScenarioVariantJob, job_id).status == "running"
    assert db.query(Scenario).filter(Scenario.parent_scenario_id == source_id).count() == 0
    db.close()


def test_successful_variant_keeps_source_and_numbers_suffixes(monkeypatch):
    source_id = _draft_source()
    monkeypatch.setattr(worker, "generate_and_simulate", _fake_generated)
    first, second = _job(source_id), _job(source_id)
    worker.process_scenario_variant(first)
    worker.process_scenario_variant(second)
    db = SessionLocal()
    source = db.get(Scenario, source_id)
    variants = db.query(Scenario).filter(Scenario.parent_scenario_id == source_id).order_by(Scenario.code).all()
    assert [item.code for item in variants] == [f"{source.code}-V01", f"{source.code}-V02"]
    assert [item.id for item in variants] == [first, second]
    assert (STORAGE_ROOT / source.xosc_key).read_text(encoding="utf-8") == "SOURCE"
    assert (STORAGE_ROOT / variants[0].xosc_key).read_text(encoding="utf-8") == "<OpenSCENARIO/>"
    assert db.get(ScenarioVariantJob, first).status == "succeeded"
    db.close()


def test_variant_stores_physics_result(monkeypatch):
    # R14a: kết quả kiểm tra vật lý của lần chạy esmini khi sinh biến thể được lưu như scenario gốc.
    physics = {"version": "1.0.0", "status": "warning", "metrics": {}, "unchecked": [],
               "violations": [{"code": "DECEL_EXCEEDED", "actor": "Actor", "value": -9.1, "limit": -8.0,
                               "unit": "m/s²", "t": 2.4, "count": 3}]}

    def generated(logical, esmini):
        return Generated(xosc="<OpenSCENARIO/>", xodr="<OpenDRIVE/>", simulation=SimulationOutcome(
            xml_status="valid", sim_status="passed", physics=physics))

    source_id = _draft_source()
    monkeypatch.setattr(worker, "generate_and_simulate", generated)
    job_id = _job(source_id)
    worker.process_scenario_variant(job_id)
    db = SessionLocal()
    variant = db.get(Scenario, job_id)
    assert variant.physics_status == "warning"
    assert variant.physics_checks["violations"][0]["code"] == "DECEL_EXCEEDED"
    db.close()


def test_variant_without_physics_is_unknown(monkeypatch):
    source_id = _draft_source()
    monkeypatch.setattr(worker, "generate_and_simulate", _fake_generated)
    job_id = _job(source_id)
    worker.process_scenario_variant(job_id)
    db = SessionLocal()
    variant = db.get(Scenario, job_id)
    assert variant.physics_status == "unknown" and variant.physics_checks is None
    db.close()


def test_variant_recomputes_conflict_tags_and_stores_esmini_level(monkeypatch):
    # R51: tag xung_dot_* của biến thể theo esmini của chính nó, không chép của nguồn.
    source_id = _draft_source()
    db = SessionLocal()
    db.get(Scenario, source_id).tags = ["phanh_gap", "xung_dot_va_cham"]
    db.commit()
    db.close()

    def generated(logical, esmini):
        return Generated(xosc="<OpenSCENARIO/>", xodr="<OpenDRIVE/>", simulation=SimulationOutcome(
            xml_status="valid", sim_status="passed", conflict_level="nghiem_trong", min_ttc=1.2))

    monkeypatch.setattr(worker, "generate_and_simulate", generated)
    job_id = _job(source_id)
    worker.process_scenario_variant(job_id)
    db = SessionLocal()
    variant = db.get(Scenario, job_id)
    assert variant.tags == ["phanh_gap", "xung_dot_nghiem_trong"]
    assert variant.conflict_level == "nghiem_trong" and variant.min_ttc == 1.2
    assert db.get(Scenario, source_id).tags == ["phanh_gap", "xung_dot_va_cham"]
    db.close()


def test_safe_variant_drops_source_conflict_tag(monkeypatch):
    source_id = _draft_source()
    db = SessionLocal()
    db.get(Scenario, source_id).tags = ["xung_dot_va_cham"]
    db.commit()
    db.close()

    def generated(logical, esmini):
        return Generated(xosc="<OpenSCENARIO/>", xodr="<OpenDRIVE/>", simulation=SimulationOutcome(
            xml_status="valid", sim_status="passed", conflict_level="khong", min_ttc=None))

    monkeypatch.setattr(worker, "generate_and_simulate", generated)
    job_id = _job(source_id)
    worker.process_scenario_variant(job_id)
    db = SessionLocal()
    variant = db.get(Scenario, job_id)
    assert variant.tags == [] and variant.conflict_level == "khong" and variant.min_ttc is None
    db.close()


def test_generation_error_removes_partial_directory(monkeypatch):
    source_id = _draft_source()
    job_id = _job(source_id)
    monkeypatch.setattr(worker, "generate_and_simulate", _fake_generated)
    original = Path.write_text

    def fail_variant_xosc(self, data, *args, **kwargs):
        if self.name == "scenario.xosc" and job_id in self.parts:
            raise OSError("disk")
        return original(self, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_variant_xosc)
    worker.process_scenario_variant(job_id)
    db = SessionLocal()
    job = db.get(ScenarioVariantJob, job_id)
    source = db.get(Scenario, source_id)
    assert job.status == "failed" and "OSError" in job.error
    assert job.scenario_id is None
    assert not (STORAGE_ROOT / "scenarios" / job_id).exists()
    assert (STORAGE_ROOT / source.xosc_key).read_text(encoding="utf-8") == "SOURCE"
    assert db.query(Scenario).filter(Scenario.parent_scenario_id == source_id).count() == 0
    db.close()


def test_restart_reaps_partial_running_job_and_keeps_finished_files():
    source_id = _draft_source()
    partial_id = _job(source_id, status="running")
    partial = STORAGE_ROOT / "scenarios" / partial_id
    partial.mkdir(parents=True)
    (partial / "scenario.xosc").write_text("PARTIAL", encoding="utf-8")
    done_id = _job(source_id, status="running")
    done_dir = STORAGE_ROOT / "scenarios" / done_id
    done_dir.mkdir(parents=True)
    (done_dir / "scenario.xosc").write_text("DONE", encoding="utf-8")
    db = SessionLocal()
    source = db.get(Scenario, source_id)
    event = Event(code=f"EVT-{uuid4().hex[:8].upper()}", run_id=source.run_id, event_type="hard_braking",
                  scene_id="scene-1")
    db.add(event)
    db.flush()
    db.add(Scenario(id=done_id, code=f"{source.code}-V01", event_id=event.id, run_id=source.run_id,
                    parent_scenario_id=source_id, xosc_key=f"scenarios/{done_id}/scenario.xosc"))
    db.get(ScenarioVariantJob, done_id).scenario_id = done_id
    db.commit()
    db.close()

    worker.recover_interrupted_variant_jobs()

    db = SessionLocal()
    partial_job = db.get(ScenarioVariantJob, partial_id)
    done_job = db.get(ScenarioVariantJob, done_id)
    assert partial_job.status == "failed" and "Hãy tạo lại" in partial_job.error
    assert not partial.exists()
    assert done_job.status == "succeeded"
    assert (done_dir / "scenario.xosc").read_text(encoding="utf-8") == "DONE"
    assert (STORAGE_ROOT / db.get(Scenario, source_id).xosc_key).read_text(encoding="utf-8") == "SOURCE"
    db.close()


def test_only_the_default_queue_worker_reaps_variant_jobs():
    def sender(names):
        queues = SimpleNamespace(values=lambda: [SimpleNamespace(name=name) for name in names])
        return SimpleNamespace(app=SimpleNamespace(amqp=SimpleNamespace(queues=queues)))

    assert worker._worker_consumes_default_queue(sender(["celery"])) is True
    assert worker._worker_consumes_default_queue(sender(["carla-review"])) is False
    assert worker._worker_consumes_default_queue(SimpleNamespace()) is False


def test_enqueue_failure_deletes_only_an_unclaimed_job(monkeypatch):
    source_id = _draft_source()

    def explode(_job_id):
        raise ConnectionError("redis down")

    monkeypatch.setattr(main.process_scenario_variant, "delay", explode)
    response = TestClient(main.app).post(
        f"/api/v1/scenarios/{source_id}/variants", headers=ENGINEER, json={"values": VALUES})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "VARIANT_QUEUE_UNAVAILABLE"
    db = SessionLocal()
    assert db.query(ScenarioVariantJob).filter_by(source_scenario_id=source_id).count() == 0
    assert db.query(Scenario).filter(Scenario.parent_scenario_id == source_id).count() == 0
    db.close()


def test_enqueue_failure_keeps_a_job_the_worker_already_claimed(monkeypatch):
    source_id = _draft_source()

    def claim_then_fail(job_id):
        db = SessionLocal()
        row = db.get(ScenarioVariantJob, job_id)
        row.status = "running"
        row.started_at = datetime.now(UTC)
        db.commit()
        db.close()
        raise ConnectionError("broker accepted then failed")

    monkeypatch.setattr(main.process_scenario_variant, "delay", claim_then_fail)
    response = TestClient(main.app).post(
        f"/api/v1/scenarios/{source_id}/variants", headers=ENGINEER, json={"values": VALUES})
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "running"
    db = SessionLocal()
    assert db.get(ScenarioVariantJob, body["id"]).status == "running"
    db.close()
