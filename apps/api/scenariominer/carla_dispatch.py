"""Durable CARLA queue. PostgreSQL session lock covers the full execution."""

import hashlib
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select

from .carla_endpoint import endpoint_identity, endpoint_lock, locked_endpoint
from .db import SessionLocal
from .models import CarlaEndpoint, ReviewSimulation, Run, Scenario
from .review_simulations import job_directory, stored_file

CARLA_SIMULATORS = ("carla", "carla_opendrive")


def _snapshot_inputs(scenario, inputs):
    inputs.mkdir(parents=True, exist_ok=True)
    for key in (scenario.xosc_key, scenario.xodr_key):
        shutil.copy2(stored_file(key), inputs)
    source = stored_file(scenario.xosc_key)
    for name in ("logical.json", "trajectory.json"):
        shutil.copy2(source.with_name(name), inputs / name)


def fingerprint(scenario, simulator: str = "carla"):
    prefix = (b"carla-0.9.16:OpenDriveMap:three-cameras:v1"
              if simulator == "carla_opendrive"
              else b"carla-0.9.16:Town05:three-cameras:v1")
    digest = hashlib.sha256(prefix)
    core = Path(__file__).parent / "pipeline_core"
    for path in (core / "carla_review.py", core / "carla_assets" / "scenariominer_vehicle_control.py"):
        digest.update(path.read_bytes())
    digest.update((core / "review_physics.py").read_bytes())
    if simulator == "carla_opendrive":
        digest.update((core / "carla_visuals.py").read_bytes())
        digest.update(os.getenv("CARLA_OPENDRIVE_DRESSING", "true").encode())
        digest.update(os.getenv("CARLA_OPENDRIVE_SURROUNDINGS", "true").encode())
        visual_config = os.getenv("CARLA_OPENDRIVE_VISUAL_CONFIG")
        if visual_config:
            try:
                digest.update(b"explicit-visual-config:" + Path(visual_config).read_bytes())
            except OSError:
                return None
    for key in (scenario.xosc_key, scenario.xodr_key):
        path = stored_file(key)
        if path is None:
            return None
        digest.update(path.read_bytes())
    for name in ("logical.json", "trajectory.json"):
        path = stored_file(scenario.xosc_key).with_name(name)
        if not path.is_file():
            return None
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _job_fingerprint(scenario, simulator: str = "carla"):
    if simulator == "carla":
        return fingerprint(scenario)
    return fingerprint(scenario, simulator=simulator)


def request_job(db, scenario, user="automatic", interactive=False, simulator: str = "carla"):
    """Caller locks the scenario, serializing automatic and user requests."""
    signature = _job_fingerprint(scenario, simulator)
    if signature is None:
        return None
    job = db.scalar(select(ReviewSimulation).where(
        ReviewSimulation.scenario_id == scenario.id,
        ReviewSimulation.simulator == simulator,
        ReviewSimulation.source_fingerprint == signature,
        ReviewSimulation.status.in_(("queued", "running")),
    ).order_by(ReviewSimulation.created_at))
    if job:
        if interactive:
            job.priority = 1
        return job
    job = ReviewSimulation(scenario_id=scenario.id, requested_by=user, simulator=simulator,
                           origin="interactive" if interactive else "automatic",
                           priority=int(interactive), source_fingerprint=signature,
                           media_status="queued")
    db.add(job)
    return job


def reconcile(db):
    """Committed scenarios are the outbox. Repeated scans recover missed wakeups."""
    scenarios = db.scalars(select(Scenario).join(Run, Scenario.run_id == Run.id).where(
        Run.status == "succeeded", Run.is_mock.is_(False),
        Scenario.parent_scenario_id.is_(None),
        Run.town05_validation_mode.is_(None),
        Scenario.xml_status == "valid", Scenario.sim_status == "passed",
        Scenario.sim_dirty.is_(False),
    ).with_for_update(of=Scenario)).all()
    for scenario in scenarios:
        signature = fingerprint(scenario)
        if signature and not db.scalar(select(ReviewSimulation.id).where(
            ReviewSimulation.scenario_id == scenario.id,
            ReviewSimulation.source_fingerprint == signature)):
            request_job(db, scenario)
    db.commit()


def next_job(db, interactive_streak=0):
    query = select(ReviewSimulation).join(Scenario).join(Run, Scenario.run_id == Run.id).where(
        ReviewSimulation.simulator.in_(CARLA_SIMULATORS), ReviewSimulation.status == "queued",
        ReviewSimulation.source_fingerprint.is_not(None), Run.status == "succeeded", Run.is_mock.is_(False),
    )
    quota = max(1, int(os.environ.get("CARLA_INTERACTIVE_QUOTA", "3")))
    order = (ReviewSimulation.priority.asc() if interactive_streak >= quota
             else ReviewSimulation.priority.desc())
    return db.scalar(query.order_by(order, ReviewSimulation.created_at)
                     .with_for_update(of=ReviewSimulation, skip_locked=True).limit(1))


def dispatch_one():
    endpoint_id, lock = endpoint_identity()
    with endpoint_lock(lock) as locked:
        if not locked:
            return
        with SessionLocal() as db:
            # Reconcile commits its outbox. Lock/read the endpoint only after
            # that commit so owner, quota and job claim stay in one transaction.
            reconcile(db)
            endpoint = locked_endpoint(db, endpoint_id)
            if endpoint.state != "idle" or endpoint.owner is not None:
                # A lock is free but a previous owner never published cleanup.
                endpoint.state = "recovery"
                db.commit()
                return
            from .service_health import observe_carla

            if observe_carla() != "connected":
                return
            job = next_job(db, endpoint.interactive_streak or 0)
            if job is None:
                return
            scenario = db.get(Scenario, job.scenario_id, with_for_update=True)
            if scenario.sim_dirty or _job_fingerprint(scenario, job.simulator) != job.source_fingerprint:
                job.status, job.error = "failed", "Nguồn đã đổi. Hãy kiểm chứng esmini lại."
                job.finished_at = datetime.now(UTC)
                db.commit()
                return
            endpoint.owner, endpoint.state = job.id, "running"
            endpoint.interactive_streak = (endpoint.interactive_streak or 0) + 1 if job.priority else 0
            inputs = job_directory(job) / "inputs"
            try:
                _snapshot_inputs(scenario, inputs)
            except OSError:
                job.status, job.media_status = "failed", "failed"
                job.error = "Không lưu được snapshot đầu vào CARLA; kiểm tra storage của worker."
                job.finished_at = datetime.now(UTC)
                endpoint.owner, endpoint.state = None, "idle"
                db.commit()
                return
            job.status, job.media_status = "running", "running"
            job.started_at = datetime.now(UTC)
            db.commit()
            from .review_simulations import run_review_simulation

            error = None
            try:
                run_review_simulation(job, scenario)
            except Exception as exc:
                error = str(exc)
            job.status, job.error = ("failed" if error else "succeeded"), error
            job.media_status = "failed" if error else "ready"
            job.finished_at = datetime.now(UTC)
            if (job_directory(job) / "recovery_required").exists():
                endpoint.state = "recovery"
            else:
                endpoint.owner, endpoint.state = None, "idle"
            db.commit()


def recover_endpoint():
    """Operator runs only after restarting CARLA and stopping old runner processes."""
    endpoint_id, lock = endpoint_identity()
    with endpoint_lock(lock) as locked:
        if not locked:
            raise RuntimeError("Endpoint vẫn có worker sở hữu.")
        with SessionLocal() as db:
            endpoint = db.get(CarlaEndpoint, endpoint_id, populate_existing=True, with_for_update=True)
            if endpoint:
                job = db.get(ReviewSimulation, endpoint.owner) if endpoint.owner else None
                if job and job.status == "running":
                    job.status, job.media_status = "failed", "failed"
                    job.error = "Worker gián đoạn. Endpoint đã phục hồi, hãy chạy lại."
                    job.finished_at = datetime.now(UTC)
                endpoint.state, endpoint.owner = "idle", None
                db.commit()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm-server-restarted-and-runners-stopped", action="store_true", required=True)
    parser.parse_args()
    recover_endpoint()
