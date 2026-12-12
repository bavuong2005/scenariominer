from uuid import uuid4

import pytest
from scenariominer import carla_dispatch as dispatch
from scenariominer.db import Base
from scenariominer.models import Event, ReviewSimulation, Run, Scenario
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session


def test_opendrive_fingerprint_tracks_visual_config_and_density(tmp_path, monkeypatch):
    from types import SimpleNamespace

    for name in ("scenario.xosc", "road.xodr", "logical.json", "trajectory.json"):
        (tmp_path / name).write_text(name)
    config = tmp_path / "visual.json"
    config.write_text('{"max_assets":10}')
    monkeypatch.setattr(dispatch, "stored_file", lambda name: tmp_path / name)
    monkeypatch.setenv("CARLA_OPENDRIVE_VISUAL_CONFIG", str(config))
    item = SimpleNamespace(xosc_key="scenario.xosc", xodr_key="road.xodr")
    first = dispatch.fingerprint(item, "carla_opendrive")
    config.write_text('{"max_assets":20}')
    second = dispatch.fingerprint(item, "carla_opendrive")
    assert first != second
    monkeypatch.setenv("CARLA_OPENDRIVE_DRESSING", "false")
    assert dispatch.fingerprint(item, "carla_opendrive") != second
    config.unlink()
    assert dispatch.fingerprint(item, "carla_opendrive") is None


@pytest.fixture
def db(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(dispatch, "fingerprint", lambda scenario: "v1-" + scenario.id)
    with Session(engine, expire_on_commit=False) as session:
        yield session


def scenario(db, state="succeeded", mock=False):
    run = Run(code=str(uuid4()), name="test", dataset="av2_val", event_types=["cut_in"],
              status=state, is_mock=mock)
    db.add(run)
    db.flush()
    event = Event(code=str(uuid4()), run_id=run.id, scene_id="scene", event_type="cut_in")
    db.add(event)
    db.flush()
    item = Scenario(code=str(uuid4()), run_id=run.id, event_id=event.id,
                    xml_status="valid", sim_status="passed", sim_dirty=False)
    db.add(item)
    db.commit()
    return item, run


def test_barrier_and_reconcile_idempotent(db):
    item, run = scenario(db, "running")
    scenario(db, mock=True)
    dispatch.reconcile(db)
    assert db.scalar(select(ReviewSimulation)) is None
    run.status = "succeeded"
    db.commit()
    dispatch.reconcile(db)
    dispatch.reconcile(db)
    assert len(db.scalars(select(ReviewSimulation)).all()) == 1
    assert dispatch.next_job(db).scenario_id == item.id


def test_snapshot_storage_failure_finishes_job_without_claim_loop(db, tmp_path, monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace

    item, _ = scenario(db)
    job = dispatch.request_job(db, item, interactive=True)
    db.commit()
    endpoint = SimpleNamespace(state="idle", owner=None, interactive_streak=0)
    monkeypatch.setattr(dispatch, "SessionLocal", lambda: nullcontext(db))
    monkeypatch.setattr(dispatch, "endpoint_identity", lambda: ("test", 1))
    monkeypatch.setattr(dispatch, "endpoint_lock", lambda _: nullcontext(True))
    monkeypatch.setattr(dispatch, "locked_endpoint", lambda *_: endpoint)
    monkeypatch.setattr(dispatch, "reconcile", lambda _: None)
    monkeypatch.setattr(dispatch, "next_job", lambda *_: job)
    monkeypatch.setattr(dispatch, "job_directory", lambda _: tmp_path)
    monkeypatch.setattr("scenariominer.service_health.observe_carla", lambda: "connected")

    def unavailable(*_):
        raise OSError("disk full")

    monkeypatch.setattr(dispatch, "_snapshot_inputs", unavailable)
    dispatch.dispatch_one()
    assert job.status == job.media_status == "failed"
    assert job.finished_at is not None
    assert "snapshot" in job.error
    assert endpoint.state == "idle" and endpoint.owner is None


def test_promote_pending_same_job_and_continue_background(db):
    first, _ = scenario(db)
    second, _ = scenario(db)
    dispatch.reconcile(db)
    original = db.scalar(select(ReviewSimulation).where(ReviewSimulation.scenario_id == second.id))
    promoted = dispatch.request_job(db, second, "reviewer", interactive=True)
    db.flush()
    assert original.id == promoted.id
    assert dispatch.next_job(db).id == promoted.id
    promoted.status = "succeeded"
    db.commit()
    assert dispatch.next_job(db).scenario_id == first.id
    dispatch.reconcile(db)
    assert len(db.scalars(select(ReviewSimulation)).all()) == 2


def test_interactive_before_barrier_waits_and_quota_prevents_starvation(db):
    item, run = scenario(db, "running")
    dispatch.request_job(db, item, interactive=True)
    db.commit()
    assert dispatch.next_job(db) is None
    run.status = "succeeded"
    background, _ = scenario(db)
    dispatch.reconcile(db)
    assert dispatch.next_job(db).scenario_id == item.id
    assert dispatch.next_job(db, interactive_streak=3).scenario_id == background.id


def test_rescore_keeps_prior_result_and_media(db, tmp_path, monkeypatch):
    from scenariominer import main

    item, _ = scenario(db)
    job = dispatch.request_job(db, item)
    job.status, job.media_status = "succeeded", "ready"
    job.physics_result = {"version": "old", "status": "warning"}
    db.commit()
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    (inputs / "scenario.xosc").write_text("snapshot")
    monkeypatch.setattr(main, "job_directory", lambda _: tmp_path)
    monkeypatch.setattr("scenariominer.pipeline_core.review_physics.evaluate",
                        lambda *_: {"version": "new", "status": "passed"})
    result = main.rescore_review(item.id, job.id, db, None)
    assert result["physics_result"]["version"] == "new"
    assert job.physics_history[0]["result"]["version"] == "old"
    assert job.media_status == "ready"
