"""Review jobs share the Scenario storage volume and keep their own status."""

import json
import math
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .config import ESMINI_BIN, STORAGE_ROOT
from .models import ReviewSimulation, Scenario
from .pipeline import revalidate

ACTIVE_STATUSES = ("queued", "running")
QUEUE_TIMEOUT = timedelta(minutes=5)
RUN_TIMEOUT = timedelta(minutes=4)


class ReviewSimulationError(Exception):
    """A short message suitable for the reviewer."""


CARLA_SIMULATORS = ("carla", "carla_opendrive")


def expire_job(job: ReviewSimulation, now: datetime) -> bool:
    if job.simulator in CARLA_SIMULATORS and job.source_fingerprint:
        return False
    if job.status not in ACTIVE_STATUSES:
        return False
    started = job.started_at
    anchor = started or job.created_at
    if anchor.tzinfo is None:
        anchor = anchor.replace(tzinfo=UTC)
    if now - anchor <= (RUN_TIMEOUT if started else QUEUE_TIMEOUT):
        return False
    job.status = "failed"
    job.error = "Lần chạy quá thời hạn. Kiểm tra worker rồi chạy lại."
    job.finished_at = now
    return True


def stored_file(key: str | None) -> Path | None:
    if not key:
        return None
    root = STORAGE_ROOT.resolve()
    path = (root / key).resolve()
    return path if path.is_relative_to(root) and path.is_file() else None


def job_directory(job: ReviewSimulation) -> Path:
    return STORAGE_ROOT / "scenarios" / job.scenario_id / "review" / job.id


def run_review_simulation(job: ReviewSimulation, scenario: Scenario) -> None:
    xosc = stored_file(scenario.xosc_key)
    snapshot = job_directory(job) / "inputs" / "scenario.xosc"
    if job.simulator in CARLA_SIMULATORS and snapshot.is_file():
        xosc = snapshot
    if xosc is None:
        raise ReviewSimulationError("Kịch bản không có file OpenSCENARIO.")
    try:
        logical = json.loads(xosc.with_name("logical.json").read_text(encoding="utf-8"))
        duration = float(logical["duration"])
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError("invalid scenario duration")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise ReviewSimulationError("Không đọc được tham số của kịch bản.") from exc

    directory = job_directory(job)
    directory.mkdir(parents=True, exist_ok=True)
    if job.simulator == "esmini":
        result = revalidate(xosc, logical, ESMINI_BIN)
        if result.sim_status != "passed" or result.trajectory is None:
            raise ReviewSimulationError(result.failure_reason or "esmini không tạo được quỹ đạo phát lại.")
        (directory / "trajectory.json").write_text(json.dumps(result.trajectory, allow_nan=False), encoding="utf-8")
    else:
        from .pipeline_core.carla_review import CarlaReviewError, render_carla, render_carla_opendrive

        road = stored_file(scenario.xodr_key)
        if snapshot.is_file():
            road = snapshot.with_name(Path(scenario.xodr_key).name)
        if road is None:
            raise ReviewSimulationError("Kịch bản không có đường OpenDRIVE để chạy CARLA.")
        try:
            if job.simulator == "carla_opendrive":
                render_carla_opendrive(xosc, road, duration, directory)
            elif scenario.event.run.town05_validation_mode == "disabled":
                render_carla(xosc, road, duration, directory, allow_fallback=True)
            else:
                render_carla(xosc, road, duration, directory)
        except CarlaReviewError as exc:
            from .pipeline_core.review_physics import evaluate

            job.physics_result = evaluate(directory, xosc)
            raise ReviewSimulationError(str(exc)) from exc
        from .pipeline_core.review_physics import evaluate

        try:
            physics = evaluate(directory, xosc)
            (directory / "physics.json").write_text(json.dumps(physics, allow_nan=False), encoding="utf-8")
        except Exception:
            physics = {"status": "error", "reason": "Không hoàn tất kiểm chứng vật lý; video vẫn xem được."}
        job.physics_result = physics
