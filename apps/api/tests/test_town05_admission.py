"""Admission tests mock CARLA, not the gate, its publication barrier or persistence."""

import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from scenariominer import carla_dispatch, main, worker
from scenariominer import carla_endpoint as endpoint
from scenariominer import town05_admission as admission
from scenariominer.config import STORAGE_ROOT
from scenariominer.db import Base, SessionLocal, ensure_schema
from scenariominer.models import Event, ReviewSimulation, Run, Scenario
from scenariominer.pipeline import MockPipeline, PipelineEvent, PipelineResult
from scenariominer.pipeline_core.carla_review import TOWN, CarlaReviewError
from scenariominer.pipeline_core.generate import SimulationOutcome
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ENGINEER = {"Authorization": "Bearer demo-engineer"}


def candidate(name="good", kind="pedestrian_crossing"):
    return PipelineEvent(kind, name, 0, 2, None, [], xosc=name, xodr="road",
                         logical={"duration": 2.0, "event_id": "source-" + name},
                         simulation=SimulationOutcome(xml_status="valid", sim_status="passed",
                                                      trajectory={"entities": {}}))


@pytest.fixture
def renderer(monkeypatch):
    ensure_schema()
    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(admission, "admission_endpoint", lambda *_: nullcontext())
    calls = []

    def preflight(xosc, road, duration, directory):
        name = xosc.read_text(encoding="utf-8")
        calls.append(name)
        assert road.is_file()
        if name == "spawn-error":
            (directory / "carla.log").write_text("Unable to add actors\nThe scenario cannot be loaded", encoding="utf-8")
            raise CarlaReviewError("Không khởi tạo được Ego/Actor.", code="TOWN05_ACTOR_INIT_FAILED")
        if name == "infra-error":
            raise CarlaReviewError("Worker không kết nối được CARLA.", infrastructure=True)
        if name == "missing-library":
            (directory / "carla.log").write_text("ModuleNotFoundError: No module named srunner", encoding="utf-8")
            raise CarlaReviewError("ScenarioRunner dừng.")
        if name == "wrong-map":
            raise CarlaReviewError("Wrong Town05 map.", infrastructure=True)
        if name == "runtime-error":
            raise CarlaReviewError("ScenarioRunner exited nonzero.", code="TOWN05_RUNTIME_FAILED")
        return {"status": "passed", "capture": False, "telemetry": False, "map": TOWN}

    monkeypatch.setattr(admission, "preflight_carla", preflight)
    return calls


def execute_run(monkeypatch, items, during_render=None, mock=False):
    result = PipelineResult(1, items, processing_seconds=0.1)
    monkeypatch.setattr(worker, "get_pipeline", lambda _: SimpleNamespace(run=lambda **_: result))
    with SessionLocal() as db:
        run = Run(code="RUN-" + uuid4().hex[:8].upper(), name="admission test", dataset="av2_val",
                  event_types=["cut_in", "hard_braking", "pedestrian_crossing"], is_mock=mock)
        db.add(run)
        db.commit()
        run_id = run.id
    if during_render:
        original = admission.preflight_carla

        def render(*args):
            during_render(run_id)
            return original(*args)
        monkeypatch.setattr(admission, "preflight_carla", render)
    worker.process_run(run_id)
    return run_id


def test_spawn_failure_filtered_before_db_and_preflight_does_not_publish_media(monkeypatch, renderer):
    def unpublished(run_id):
        with SessionLocal() as db:
            assert db.query(Event).filter_by(run_id=run_id).count() == 0
            assert db.query(Scenario).filter_by(run_id=run_id).count() == 0
            assert db.get(Run, run_id).status == "running"

    run_id = execute_run(monkeypatch, [candidate("spawn-error"), candidate()], unpublished)
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        assert (run.status, run.town05_status, run.event_count) == ("succeeded", "preflight_passed", 1)
        assert run.town05_validation_mode == "preflight"
        assert (run.town05_candidate_count, run.town05_checked_count, run.town05_filtered_count) == (2, 2, 1)
        assert run.town05_filter_reasons == [{"code": "TOWN05_ACTOR_INIT_FAILED", "count": 1,
                                            "message": admission.MESSAGES["TOWN05_ACTOR_INIT_FAILED"]}]
        scenario = db.query(Scenario).filter_by(run_id=run_id).one()
        assert scenario.event.scene_id == "good"
        assert db.query(ReviewSimulation).filter_by(scenario_id=scenario.id).count() == 0
        carla_dispatch.reconcile(db)
        assert db.query(ReviewSimulation).filter_by(scenario_id=scenario.id).count() == 0
    assert renderer == ["spawn-error", "good"]
    reports = list((STORAGE_ROOT / "runs" / run_id / "town05").glob("*/admission.json"))
    report = json.loads(reports[0].read_text(encoding="utf-8"))
    assert [row["status"] for row in report["candidates"]] == ["filtered", "passed"]
    assert "vỉa hè" not in json.dumps(report, ensure_ascii=False)
    evidence = list((STORAGE_ROOT / "runs" / run_id / "town05").glob("*/00002/preflight.json"))
    assert evidence and json.loads(evidence[0].read_text())["capture"] is False
    assert not list((STORAGE_ROOT / "runs" / run_id / "town05").rglob("*.mp4"))
    assert not list((STORAGE_ROOT / "runs" / run_id / "town05").rglob("manifest.json"))
    with TestClient(main.app) as client:
        progress = client.get(f"/api/v1/runs/{run_id}/carla-progress", headers=ENGINEER).json()
    assert progress["phase"] == "review_on_demand"
    assert (progress["queued"], progress["not_requested"]) == (0, 1)


def test_publication_obeys_foreign_keys_with_no_orm_relationship(monkeypatch, renderer):
    engine = create_engine("sqlite://")
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys = ON")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(worker, "SessionLocal", sessions)
    result = PipelineResult(1, [candidate()])
    monkeypatch.setattr(worker, "get_pipeline", lambda _: SimpleNamespace(run=lambda **_: result))
    with sessions() as db:
        run = Run(code="RUN-FK-TEST", name="foreign keys", dataset="av2_val", event_types=["pedestrian_crossing"],
                  is_mock=False)
        db.add(run)
        db.commit()
        run_id = run.id
    worker.process_run(run_id)
    with sessions() as db:
        assert db.get(Run, run_id).status == "succeeded"
        scenario = db.query(Scenario).filter_by(run_id=run_id).one()
        assert db.query(ReviewSimulation).filter_by(scenario_id=scenario.id).count() == 0


def test_all_filtered_is_successful_empty_run(monkeypatch, renderer):
    run_id = execute_run(monkeypatch, [candidate("spawn-error"), candidate("runtime-error")])
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        assert (run.status, run.event_count, run.town05_filtered_count) == ("succeeded", 0, 2)
        assert run.progress == 100 and run.town05_status == "preflight_passed"
        assert db.query(Event).filter_by(run_id=run_id).count() == 0


@pytest.mark.parametrize("failure", ["infra-error", "missing-library", "wrong-map"])
def test_infrastructure_failure_aborts_whole_run_without_publishing(monkeypatch, renderer, failure):
    run_id = execute_run(monkeypatch, [candidate(), candidate(failure)])
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        assert (run.status, run.town05_status, run.event_count) == ("failed", "preflight_failed", 0)
        assert "CARLA_ADMISSION_UNAVAILABLE" in run.error_summary
        assert run.town05_filtered_count == 0 and run.town05_checked_count == 1
        assert db.query(Event).filter_by(run_id=run_id).count() == 0
        assert db.query(Scenario).filter_by(run_id=run_id).count() == 0
    with TestClient(main.app) as client:
        progress = client.get(f"/api/v1/runs/{run_id}/carla-progress", headers=ENGINEER).json()
    assert progress["phase"] == "preflight_failed"


def test_runtime_failure_is_candidate_rejection(monkeypatch, renderer):
    name = "runtime-error"
    run_id = execute_run(monkeypatch, [candidate(name)])
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        assert run.event_count == 0 and run.town05_filtered_count == 1
        assert run.town05_filter_reasons[0]["code"] == "TOWN05_RUNTIME_FAILED"


def test_missing_input_is_filtered_without_claiming_carla(monkeypatch, renderer):
    item = candidate()
    item.xosc = None
    run_id = execute_run(monkeypatch, [item])
    assert renderer == []
    with SessionLocal() as db:
        assert db.get(Run, run_id).town05_filter_reasons[0]["code"] == "TOWN05_INPUT_MISSING"


def test_no_blacklist_or_event_type_exclusion(monkeypatch, renderer):
    items = [candidate(kind, kind) for kind in ("cut_in", "hard_braking", "pedestrian_crossing")]
    run_id = execute_run(monkeypatch, items)
    with SessionLocal() as db:
        assert db.get(Run, run_id).event_count == 3
        assert {e.event_type for e in db.query(Event).filter_by(run_id=run_id)} == {e.event_type for e in items}


def test_empty_result_requires_no_carla_and_mock_never_enters_gate(monkeypatch, renderer):
    run_id = execute_run(monkeypatch, [])
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        assert run.status == "succeeded" and run.town05_candidate_count == 0
    monkeypatch.setattr(worker, "admit_town05", lambda *_: pytest.fail("mock must not call admission"))
    result = MockPipeline().run(run_id="mock", dataset="av2_val", dataset_path=None,
                                max_scenes=1, event_types=["cut_in"], progress=lambda *_: None)
    mock_id = execute_run(monkeypatch, result.events, mock=True)
    with SessionLocal() as db:
        run = db.get(Run, mock_id)
        assert run.status == "succeeded" and run.town05_status is None
    assert not renderer


def test_generic_load_failure_is_not_labelled_xml_error(tmp_path):
    (tmp_path / "carla.log").write_text("The scenario cannot be loaded", encoding="utf-8")
    assert admission._reason(CarlaReviewError("load failure"), tmp_path) == "TOWN05_RUNTIME_FAILED"


@pytest.mark.parametrize("message", [
    "RuntimeError: time-out of 40000ms while waiting for the simulator",
    "rpc::rpc_error during tick", "Connection reset by peer", "Failed to connect to CARLA",
])
def test_runner_connection_errors_are_not_scenario_rejections(tmp_path, message):
    (tmp_path / "carla.log").write_text(message, encoding="utf-8")
    assert admission._reason(CarlaReviewError("runner stopped"), tmp_path) == admission.INFRA_ERROR


def test_api_routes_real_run_to_carla_worker_and_exposes_counts(monkeypatch, renderer):
    monkeypatch.setattr(main, "MOCK_PIPELINE", False)
    monkeypatch.setattr(main, "CARLA_REVIEW_ENABLED", True)
    calls = []
    monkeypatch.setattr(main.process_run, "apply_async",
                        lambda **kw: calls.append(kw) or SimpleNamespace(id="carla-task"))
    with TestClient(main.app) as client:
        response = client.post("/api/v1/runs", headers=ENGINEER, json={
            "name": "route test", "dataset": "av2_val", "max_scenes": 1, "event_types": ["cut_in"], "preflight_enabled": True,
        })
    assert response.status_code == 202
    body = response.json()
    assert calls == [{"args": [body["id"]], "queue": "carla-review"}]
    assert body["town05_status"] is None and body["town05_filtered_count"] == 0


def test_api_cannot_silently_disable_real_admission(monkeypatch, renderer):
    monkeypatch.setattr(main, "MOCK_PIPELINE", False)
    monkeypatch.setattr(main, "CARLA_REVIEW_ENABLED", False)
    with TestClient(main.app) as client:
        response = client.post("/api/v1/runs", headers=ENGINEER, json={
            "name": "must not run", "dataset": "av2_val", "max_scenes": 1, "event_types": ["cut_in"], "preflight_enabled": True,
        })
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "CARLA_ADMISSION_UNAVAILABLE"


@pytest.fixture
def endpoint_db(monkeypatch):
    state = SimpleNamespace(state="idle", owner=None, interactive_streak=0)
    db = Mock()
    db.__enter__ = Mock(return_value=db)
    db.__exit__ = Mock(return_value=False)
    db.get.return_value = state
    connection = Mock()
    connection.scalar.return_value = True
    engine = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"),
                             connect=lambda: nullcontext(connection))
    monkeypatch.setattr(endpoint, "engine", engine)
    monkeypatch.setattr(endpoint, "SessionLocal", lambda: db)
    monkeypatch.setattr(endpoint.time, "sleep", lambda _: None)
    monkeypatch.setattr(carla_dispatch, "next_job", lambda *_: None)
    monkeypatch.setenv("CARLA_HOST", "test-server")
    monkeypatch.setenv("SCENARIO_RUNNER_ROOT", "/test-runner")
    return state, connection


def test_admission_uses_dispatch_lock_and_releases_clean_world(endpoint_db, tmp_path):
    state, connection = endpoint_db
    assert endpoint.endpoint_identity() == carla_dispatch.endpoint_identity()
    with endpoint.admission_endpoint("test-run", tmp_path):
        assert (state.state, state.owner) == ("running", "test-run")
    assert (state.state, state.owner) == ("idle", None)
    assert "pg_try_advisory_lock" in str(connection.scalar.call_args_list[0].args[0])
    assert "pg_advisory_unlock" in str(connection.scalar.call_args_list[1].args[0])
    connection.rollback.assert_called_once()


def test_orphan_endpoint_never_grants_a_new_world_owner(endpoint_db, tmp_path):
    state, _ = endpoint_db
    state.state, state.owner = "running", "lost-worker"
    with pytest.raises(CarlaReviewError, match="recovery") as error:
        with endpoint.admission_endpoint("new-worker", tmp_path):
            pytest.fail("orphan endpoint must not be reused")
    assert error.value.infrastructure
    assert (state.state, state.owner) == ("recovery", "lost-worker")


def test_failed_cleanup_requires_recovery_not_next_candidate(endpoint_db, tmp_path):
    state, _ = endpoint_db
    with pytest.raises(CarlaReviewError, match="recovery") as error:
        with endpoint.admission_endpoint("owner", tmp_path):
            (tmp_path / "recovery_required").touch()
    assert error.value.infrastructure and state.state == "recovery" and state.owner == "owner"


def test_fast_preflight_does_not_start_capture_or_encode(monkeypatch, tmp_path):
    from scenariominer.pipeline_core import carla_review

    world = Mock()
    world.id = 42
    world.get_actors.return_value = []
    world.get_settings.return_value = "original-settings"
    client = Mock()
    client.get_world.return_value = world
    carla = SimpleNamespace(command=SimpleNamespace(DestroyActor=lambda actor_id: actor_id))
    monkeypatch.setattr(carla_review, "_prepare_carla_scenario",
                        lambda *_: (carla, client, ["scenario-runner"], tmp_path, "0.9.16"))
    process = Mock()
    process.poll.return_value = 0
    process.returncode = 0
    monkeypatch.setattr(carla_review.subprocess, "Popen", lambda *_a, **_k: process)
    monkeypatch.setattr(carla_review, "_capture", lambda *_: pytest.fail("preflight must not capture"))
    monkeypatch.setattr(carla_review, "_camera", lambda *_: pytest.fail("preflight must not create cameras"))
    monkeypatch.setattr(carla_review, "_write_video", lambda *_: pytest.fail("preflight must not encode"))

    evidence = carla_review.preflight_carla(tmp_path / "input.xosc", tmp_path / "road.xodr", 2, tmp_path)

    assert evidence["status"] == "passed" and evidence["capture"] is False
    assert evidence["telemetry"] is False
    world.apply_settings.assert_called_once_with("original-settings")
    assert not list(tmp_path.glob("*.mp4"))
    assert not (tmp_path / "manifest.json").exists()


def test_preflight_cleanup_failure_marks_recovery(monkeypatch, tmp_path):
    from scenariominer.pipeline_core import carla_review

    world = Mock()
    world.id = 42
    world.get_actors.return_value = []
    world.get_settings.return_value = "original-settings"
    world.apply_settings.side_effect = RuntimeError("restore failed")
    client = Mock()
    client.get_world.return_value = world
    carla = SimpleNamespace(command=SimpleNamespace(DestroyActor=lambda actor_id: actor_id))
    monkeypatch.setattr(carla_review, "_prepare_carla_scenario",
                        lambda *_: (carla, client, ["scenario-runner"], tmp_path, "0.9.16"))
    process = Mock()
    process.poll.return_value = 0
    process.returncode = 0
    monkeypatch.setattr(carla_review.subprocess, "Popen", lambda *_a, **_k: process)

    with pytest.raises(CarlaReviewError, match="cleanup") as error:
        carla_review.preflight_carla(tmp_path / "input.xosc", tmp_path / "road.xodr", 2, tmp_path)

    assert error.value.infrastructure
    assert (tmp_path / "recovery_required").exists()


def test_review_priority_is_observed_at_candidate_boundary(endpoint_db, tmp_path, monkeypatch):
    _, connection = endpoint_db
    pending = iter([SimpleNamespace(priority=1), None])
    monkeypatch.setattr(carla_dispatch, "next_job", lambda *_: next(pending))
    with endpoint.admission_endpoint("owner", tmp_path):
        pass
    assert connection.scalar.call_count == 4  # acquire/defer/unlock, then acquire/finish/unlock
    assert connection.rollback.call_count == 2


@pytest.mark.parametrize("failure", [ValueError("unexpected preflight error"), KeyboardInterrupt()])
def test_unexpected_admission_exception_releases_lock_and_keeps_recovery(endpoint_db, tmp_path, failure):
    state, connection = endpoint_db
    with pytest.raises(type(failure)):
        with endpoint.admission_endpoint("owner", tmp_path):
            raise failure
    assert (state.state, state.owner) == ("recovery", "owner")
    assert "pg_advisory_unlock" in str(connection.scalar.call_args.args[0])
    connection.invalidate.assert_not_called()


@pytest.mark.parametrize("failure_at", ["claim", "finish"])
def test_db_failure_cannot_skip_advisory_unlock(endpoint_db, tmp_path, failure_at):
    _, connection = endpoint_db
    db = endpoint.SessionLocal()
    # Claim and cleanup each have exactly one commit, without an intermediate
    # commit between locking the endpoint and updating owner/state/quota.
    db.commit.side_effect = ([RuntimeError("db unavailable")] if failure_at == "claim"
                             else [None, RuntimeError("db unavailable")])
    with pytest.raises(RuntimeError, match="db unavailable"):
        with endpoint.admission_endpoint("owner", tmp_path):
            assert failure_at == "finish"
    assert "pg_advisory_unlock" in str(connection.scalar.call_args.args[0])


@pytest.mark.parametrize("operation", ["acquire", "rollback", "unlock", "unconfirmed_unlock"])
def test_uncertain_lock_is_invalidated_not_returned_to_pool(endpoint_db, operation):
    _, connection = endpoint_db
    if operation == "acquire":
        connection.scalar.side_effect = RuntimeError("lost reply")
    elif operation == "rollback":
        connection.rollback.side_effect = RuntimeError("lost connection")
    else:
        connection.scalar.side_effect = [True, False if operation == "unconfirmed_unlock" else RuntimeError("unlock")]
    with pytest.raises((RuntimeError, CarlaReviewError)):
        with endpoint.endpoint_lock(123):
            assert operation != "acquire"
    connection.invalidate.assert_called_once()


def test_busy_endpoint_does_not_unlock_another_owner(endpoint_db):
    _, connection = endpoint_db
    connection.scalar.return_value = False
    with endpoint.endpoint_lock(123) as locked:
        assert not locked
    assert connection.scalar.call_count == 1
    connection.rollback.assert_not_called()
    connection.invalidate.assert_not_called()


def test_deferred_admission_rechecks_owner_and_quota(endpoint_db, tmp_path, monkeypatch):
    state, connection = endpoint_db
    streaks = []

    def next_job(db, streak):
        streaks.append(streak)
        return SimpleNamespace(priority=1)

    def interleave(_):
        # Another dispatcher ran while admission had released both locks.
        state.state, state.owner, state.interactive_streak = "running", "review-job", 2

    monkeypatch.setattr(carla_dispatch, "next_job", next_job)
    monkeypatch.setattr(endpoint.time, "sleep", interleave)
    with pytest.raises(CarlaReviewError, match="recovery"):
        with endpoint.admission_endpoint("owner", tmp_path):
            pytest.fail("must not overwrite the new owner")
    assert (state.state, state.owner, state.interactive_streak) == ("recovery", "review-job", 2)
    assert streaks == [0]
    assert connection.rollback.call_count == 2


def test_deferred_admission_uses_updated_quota(endpoint_db, tmp_path, monkeypatch):
    state, _ = endpoint_db
    streaks = []

    def next_job(db, streak):
        streaks.append(streak)
        return SimpleNamespace(priority=1 if streak == 0 else 0)

    monkeypatch.setattr(carla_dispatch, "next_job", next_job)
    monkeypatch.setattr(endpoint.time, "sleep", lambda _: setattr(state, "interactive_streak", 3))
    with endpoint.admission_endpoint("owner", tmp_path):
        assert state.interactive_streak == 0
    assert streaks == [0, 3]
    assert endpoint.SessionLocal().get.call_args.kwargs["populate_existing"] is True


@pytest.mark.parametrize("cleanup_error", ["", "destroy failed"])
def test_fast_spawn_failure_cleans_only_new_actors(monkeypatch, tmp_path, cleanup_error):
    from scenariominer.pipeline_core import carla_review

    original = SimpleNamespace(id=10, type_id="vehicle.audi.a2", attributes={"role_name": "Ego"})
    abandoned = SimpleNamespace(id=11, type_id="walker.pedestrian.0001", attributes={"role_name": "Actor"})
    world = Mock()
    world.id = 42
    world.get_actors.side_effect = [[original], [original, abandoned], [original, abandoned]]
    client = Mock()
    client.get_world.return_value = world
    client.apply_batch_sync.return_value = [SimpleNamespace(error=cleanup_error)]
    process = Mock()
    process.poll.return_value = 0  # exits before the capture loop ever observes the actors
    process.wait.return_value = 0
    monkeypatch.setattr(carla_review.subprocess, "Popen", lambda *_a, **_k: nullcontext(process))
    carla = SimpleNamespace(command=SimpleNamespace(DestroyActor=lambda actor_id: actor_id))
    with pytest.raises(CarlaReviewError, match="frame chung"):
        carla_review._capture(carla, client, ["runner"], tmp_path, tmp_path, 2)
    client.apply_batch_sync.assert_called_once_with([11], False)
    assert (tmp_path / "recovery_required").exists() == bool(cleanup_error)


def test_first_camera_failure_is_infrastructure_and_does_not_retry(monkeypatch, tmp_path):
    from scenariominer.pipeline_core import carla_review, review_physics

    ego = SimpleNamespace(id=10, type_id="vehicle.audi.a2", attributes={"role_name": "Ego"})
    actor = SimpleNamespace(id=11, type_id="walker.pedestrian.0001", attributes={"role_name": "Actor"})
    world = Mock()
    world.id = 42
    world.get_actors.side_effect = [[], [ego, actor], [], []]
    client = Mock()
    client.get_world.return_value = world
    process = Mock()
    process.poll.return_value = None
    monkeypatch.setattr(carla_review.subprocess, "Popen", lambda *_a, **_k: nullcontext(process))
    telemetry = Mock()
    monkeypatch.setattr(review_physics, "Telemetry", telemetry)
    camera = Mock(side_effect=RuntimeError("sensor unavailable"))
    monkeypatch.setattr(carla_review, "_camera", camera)
    with pytest.raises(CarlaReviewError) as error:
        carla_review._capture(Mock(), client, ["runner"], tmp_path, tmp_path, 2)
    assert error.value.infrastructure
    assert telemetry.call_count == camera.call_count == 1
    telemetry.return_value.close.assert_called_once()
    process.kill.assert_called_once()
