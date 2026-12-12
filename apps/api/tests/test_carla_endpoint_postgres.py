"""Opt-in locking tests: SCENARIOMINER_TEST_POSTGRES_URL must name a disposable test DB.

CARLA is mocked, but row locks, advisory locks, transactions and the pool are real.
Every test creates and removes only its own randomly named schema.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from scenariominer import carla_dispatch, carla_endpoint, review_simulations, service_health
from scenariominer.db import Base
from scenariominer.models import CarlaEndpoint, Event, ReviewSimulation, Run, Scenario
from scenariominer.pipeline_core.carla_review import CarlaReviewError
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateSchema, DropSchema


@pytest.fixture
def postgres(monkeypatch):
    url = os.getenv("SCENARIOMINER_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("Set SCENARIOMINER_TEST_POSTGRES_URL to a disposable PostgreSQL test DB")
    engine = create_engine(url, connect_args={"options": "-c lock_timeout=2000 -c statement_timeout=5000"})
    schema = "endpoint_test_" + uuid4().hex
    with engine.begin() as connection:
        connection.execute(CreateSchema(schema))
    scoped = engine.execution_options(schema_translate_map={None: schema})
    sessions = sessionmaker(bind=scoped, autoflush=False, expire_on_commit=False)
    try:
        Base.metadata.create_all(scoped)
        monkeypatch.setattr(carla_endpoint, "engine", scoped)
        monkeypatch.setattr(carla_endpoint, "SessionLocal", sessions)
        monkeypatch.setattr(carla_dispatch, "SessionLocal", sessions)
        monkeypatch.setenv("CARLA_HOST", schema)
        monkeypatch.setenv("CARLA_PORT", "2000")
        monkeypatch.setenv("SCENARIO_RUNNER_ROOT", "/test-runner")
        yield scoped, sessions
    finally:
        Base.metadata.drop_all(scoped)
        with engine.begin() as connection:
            connection.execute(DropSchema(schema))
        engine.dispose()


def test_admission_excludes_other_connections_and_dispatcher(postgres, tmp_path, monkeypatch):
    _, sessions = postgres
    endpoint_id, key = carla_endpoint.endpoint_identity()
    monkeypatch.setattr(carla_dispatch, "reconcile", lambda _: pytest.fail("dispatcher entered an owned endpoint"))

    def contender():
        with carla_endpoint.endpoint_lock(key) as locked:
            assert not locked
        carla_dispatch.dispatch_one()

    with carla_endpoint.admission_endpoint("owner", tmp_path):
        with ThreadPoolExecutor(max_workers=2) as executor:
            tasks = [executor.submit(contender) for _ in range(2)]
            for task in tasks:
                task.result(timeout=10)
        with sessions() as db:
            row = db.get(CarlaEndpoint, endpoint_id)
            assert (row.state, row.owner, row.interactive_streak) == ("running", "owner", 0)
    with sessions() as db:
        row = db.get(CarlaEndpoint, endpoint_id)
        assert (row.state, row.owner) == ("idle", None)
    with carla_endpoint.endpoint_lock(key) as locked:
        assert locked


def test_defer_to_dispatcher_releases_rows_and_reloads_committed_quota(postgres, tmp_path, monkeypatch):
    _, sessions = postgres
    endpoint_id, key = carla_endpoint.endpoint_identity()
    owner = str(uuid4())
    inputs = tmp_path / "source"
    inputs.mkdir()
    for name in ("scenario.xosc", "straight_road.xodr", "logical.json", "trajectory.json"):
        (inputs / name).write_text("test input", encoding="utf-8")
    with sessions() as db:
        run = Run(code="RUN-TEST", name="test", dataset="av2_val", event_types=["cut_in"],
                  is_mock=False, status="succeeded", town05_validation_mode="preflight")
        db.add(run)
        db.flush()
        source = Event(code="EVT-TEST", run_id=run.id, scene_id="scene", event_type="cut_in")
        db.add(source)
        db.flush()
        scenario = Scenario(code="SCN-TEST", run_id=run.id, event_id=source.id, sim_status="passed",
                            xml_status="valid", sim_dirty=False, xosc_key="scenario.xosc", xodr_key="straight_road.xodr")
        db.add(scenario)
        db.flush()
        jobs = [ReviewSimulation(scenario_id=scenario.id, requested_by="reviewer", simulator="carla",
                                 status="queued", priority=priority, source_fingerprint="test-signature")
                for priority in (1, 1, 0)]
        db.add_all(jobs)
        db.commit()
        job_ids = [job.id for job in jobs]

    monkeypatch.setenv("CARLA_INTERACTIVE_QUOTA", "1")
    monkeypatch.setattr(service_health, "observe_carla", lambda: "connected")
    monkeypatch.setattr(carla_dispatch, "fingerprint", lambda _: "test-signature")
    monkeypatch.setattr(carla_dispatch, "stored_file", lambda key: inputs / key)
    monkeypatch.setattr(carla_dispatch, "job_directory", lambda job: tmp_path / job.id)
    rendered = []

    def render(job, scenario):
        with sessions() as db:
            row = db.get(CarlaEndpoint, endpoint_id)
            stored_job = db.get(ReviewSimulation, job.id)
            assert (row.state, row.owner, row.interactive_streak) == ("running", job.id, 1)
            assert stored_job.status == "running"
        with carla_endpoint.endpoint_lock(key) as locked:
            assert not locked
        rendered.append(job.id)

    def dispatch_after_defer(_):
        # This runs exactly between two admission lock attempts. PostgreSQL row
        # lock_timeout also catches a leaked admission transaction here.
        assert not rendered
        with ThreadPoolExecutor(max_workers=1) as executor:
            executor.submit(carla_dispatch.dispatch_one).result(timeout=10)

    monkeypatch.setattr(review_simulations, "run_review_simulation", render)
    monkeypatch.setattr(carla_endpoint.time, "sleep", dispatch_after_defer)

    with carla_endpoint.admission_endpoint(owner, tmp_path):
        with sessions() as db:
            row = db.get(CarlaEndpoint, endpoint_id)
            assert (row.state, row.owner, row.interactive_streak) == ("running", owner, 0)
            assert db.get(ReviewSimulation, job_ids[0]).status == "succeeded"
            assert db.get(ReviewSimulation, job_ids[1]).status == "queued"
            assert db.get(ReviewSimulation, job_ids[2]).status == "queued"
    assert rendered == [job_ids[0]]


def test_unexpected_exception_releases_real_lock_but_requires_recovery(postgres, tmp_path):
    _, sessions = postgres
    endpoint_id, key = carla_endpoint.endpoint_identity()
    with pytest.raises(ValueError, match="unexpected"):
        with carla_endpoint.admission_endpoint("owner", tmp_path):
            raise ValueError("unexpected")
    with carla_endpoint.endpoint_lock(key) as locked:
        assert locked
    with sessions() as db:
        row = db.get(CarlaEndpoint, endpoint_id)
        assert (row.state, row.owner) == ("recovery", "owner")
    with pytest.raises(CarlaReviewError, match="recovery"):
        with carla_endpoint.admission_endpoint("new-owner", tmp_path):
            pytest.fail("unclean world must not be reused")


@pytest.mark.parametrize("phase", ["acquire", "unlock"])
def test_lost_reply_closes_physical_connection_and_releases_lock(postgres, phase):
    engine, _ = postgres
    _, key = carla_endpoint.endpoint_identity()
    statement = "pg_try_advisory_lock" if phase == "acquire" else "pg_advisory_unlock"
    hook = "after_cursor_execute" if phase == "acquire" else "before_cursor_execute"
    invalidated = []

    def lose_reply(connection, cursor, sql, parameters, context, executemany):
        if statement in sql:
            raise RuntimeError("lost lock reply")

    def on_invalidate(dbapi_connection, connection_record, exception):
        invalidated.append(connection_record)

    event.listen(engine, hook, lose_reply)
    event.listen(engine, "invalidate", on_invalidate)
    try:
        with pytest.raises(RuntimeError, match="lost lock reply"):
            with carla_endpoint.endpoint_lock(key) as locked:
                assert locked
        assert len(invalidated) == 1
    finally:
        event.remove(engine, hook, lose_reply)
        event.remove(engine, "invalidate", on_invalidate)
    with carla_endpoint.endpoint_lock(key) as locked:
        assert locked  # Not stranded on a live session in the connection pool.
