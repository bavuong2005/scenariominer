import json
import logging
import os
import shutil
import threading
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from celery import Celery
from celery.signals import worker_ready, worker_shutdown
from sqlalchemy import func, select

from .config import ESMINI_BIN, REDIS_URL, STORAGE_ROOT
from .db import SessionLocal, ensure_schema
from .models import Event, ReviewSimulation, Run, Scenario, ScenarioVariantJob
from .pipeline import PipelineError, get_pipeline, iter_artifacts, retag_conflict
from .pipeline_core.generate import generate_and_simulate
from .pipeline_core.simulate import find_esmini
from .pipeline_core.variants import apply_parameter_values
from .pipeline_core.xosc_gen import ROAD_FILE_NAME
from .review_simulations import ReviewSimulationError, expire_job, run_review_simulation
from .service_health import start_monitor
from .town05_admission import admit_town05

celery_app = Celery("scenariominer", broker=REDIS_URL, backend=REDIS_URL)
logger = logging.getLogger(__name__)
celery_app.conf.update(task_acks_late=True, worker_prefetch_multiplier=1,
                       task_reject_on_worker_lost=True, task_track_started=True)

_health_stop = None


def _worker_consumes_default_queue(sender) -> bool:
    """Carla-worker only listens on `carla-review` and must not reap variant jobs."""
    try:
        names = {queue.name for queue in sender.app.amqp.queues.values()}
    except Exception:
        return False
    return "celery" in names


@worker_ready.connect
def start_health_monitor(sender=None, **kwargs):
    global _health_stop
    if _health_stop is None:
        _health_stop = start_monitor()
        if os.getenv("CARLA_HOST"):
            threading.Thread(target=_dispatch_loop, daemon=True, name="carla-dispatch").start()
    if sender is not None and _worker_consumes_default_queue(sender):
        try:
            recover_interrupted_variant_jobs()
        except Exception:
            logger.exception("Could not recover interrupted scenario variant jobs")


def _dispatch_loop():
    from .carla_dispatch import dispatch_one

    ensure_schema()
    while _health_stop is not None and not _health_stop.is_set():
        try:
            dispatch_one()
        except Exception:
            logger.exception("CARLA dispatcher failed")
        if _health_stop is not None:
            _health_stop.wait(5)


@worker_shutdown.connect
def stop_health_monitor(**kwargs):
    global _health_stop
    if _health_stop is not None:
        _health_stop.set()
        _health_stop = None


@celery_app.task(name="scenariominer.process_review_simulation", acks_late=False)
def process_review_simulation(job_id: str):
    ensure_schema()
    with SessionLocal() as db:
        job = db.scalar(select(ReviewSimulation).where(ReviewSimulation.id == job_id).with_for_update())
        if job is None or job.status != "queued":
            return
        if job.simulator == "carla":
            # CARLA is exclusively owned by the DB dispatcher.
            return
        now = datetime.now(UTC)
        if expire_job(job, now):
            db.commit()
            return
        scenario = db.get(Scenario, job.scenario_id)
        if scenario is None or scenario.status != "submitted" or scenario.event.run.is_mock:
            job.status = "failed"
            job.error = "Kịch bản không còn ở hàng duyệt."
            job.finished_at = now
            db.commit()
            return
        job.status = "running"
        job.started_at = now
        db.commit()

        error = None
        try:
            run_review_simulation(job, scenario)
        except ReviewSimulationError as exc:
            error = str(exc)
        except Exception as exc:
            logger.exception("Review simulation failed: %s", job_id)
            error = f"Không chạy được mô phỏng ({type(exc).__name__})."

        physics_result = job.physics_result
        db.refresh(job, with_for_update=True)
        if job.status == "running":
            job.physics_result = physics_result
            job.status = "failed" if error else "succeeded"
            job.error = error
            job.finished_at = datetime.now(UTC)
            db.commit()


def variant_artifact_dir(scenario_id: str) -> Path | None:
    """Return `scenarios/<id>` only when it stays inside the scenario storage directory."""
    if not scenario_id or scenario_id in {".", ".."} or "/" in scenario_id or "\\" in scenario_id:
        return None
    root = (STORAGE_ROOT / "scenarios").resolve()
    target = (root / scenario_id).resolve()
    if target.parent != root:
        return None
    return target


def remove_variant_artifacts(scenario_id: str) -> None:
    target = variant_artifact_dir(scenario_id)
    if target is not None and target.is_dir():
        shutil.rmtree(target, ignore_errors=True)


def _locked_variant_job(db, job_id: str) -> ScenarioVariantJob | None:
    """Lock the job row and reload it. The request session may still hold a stale copy."""
    return db.get(ScenarioVariantJob, job_id, populate_existing=True, with_for_update=True)


def discard_unclaimed_variant_job(db, job_id: str) -> str | None:
    """Delete a variant job the worker has not claimed.

    Returns the live status when the worker already owns the job, so a late
    broker error cannot delete an in-flight task.
    """
    job = _locked_variant_job(db, job_id)
    if job is None:
        return None
    if job.status != "queued":
        status = job.status
        db.commit()
        return status
    db.delete(job)
    db.commit()
    return None


def recover_interrupted_variant_jobs() -> None:
    """Fail variant jobs left `running` when the default worker process died.

    The task is acknowledged on start, so a killed worker is not redelivered.
    This runs once when that worker boots, before it consumes new tasks.
    """
    ensure_schema()
    with SessionLocal() as db:
        jobs = db.scalars(
            select(ScenarioVariantJob).where(ScenarioVariantJob.status == "running").with_for_update()
        ).all()
        now = datetime.now(UTC)
        for job in jobs:
            if job.scenario_id and db.get(Scenario, job.scenario_id) is not None:
                job.status = "succeeded"
                job.finished_at = job.finished_at or now
                continue
            if job.scenario_id is None:
                remove_variant_artifacts(job.id)
            job.scenario_id = None
            job.status = "failed"
            job.error = "Worker dừng trước khi ghi xong kịch bản mới. Hãy tạo lại."
            job.finished_at = now
        db.commit()


def _mark_variant_failed(db, job_id: str, message: str) -> None:
    job = db.get(ScenarioVariantJob, job_id)
    if job is None or job.status in {"succeeded", "failed"}:
        return
    job.status = "failed"
    job.error = message
    job.scenario_id = None
    job.finished_at = datetime.now(UTC)
    db.commit()


def _claim_variant_job(db, job_id: str) -> dict | None:
    """Lock the job and its source, then snapshot the draft inputs."""
    job = db.scalar(select(ScenarioVariantJob).where(ScenarioVariantJob.id == job_id).with_for_update())
    if job is None or job.status != "queued":
        return None
    source = db.scalar(select(Scenario).where(Scenario.id == job.source_scenario_id).with_for_update())
    if source is None or source.status != "draft" or source.event.run.is_mock:
        job.status = "failed"
        job.error = "Kịch bản nguồn không còn là bản nháp hợp lệ."
        job.finished_at = datetime.now(UTC)
        db.commit()
        return None
    event = source.event
    snapshot = {
        "source_id": source.id,
        "source_code": source.code,
        "run_id": source.run_id,
        "xosc_key": source.xosc_key,
        "parameters": [dict(item) for item in (source.parameters or [])],
        "tags": list(source.tags or []),
        "values": dict(job.values or {}),
        "event_code": event.code,
        "event_type": event.event_type,
        "scene_id": event.scene_id,
        "start_time": event.start_time,
        "end_time": event.end_time,
        "confidence": event.confidence,
        "event_parameters": list(event.parameters or []),
        "track_ids": list(event.track_ids) if event.track_ids is not None else None,
        "ego_track_id": event.ego_track_id,
        "ego_is_proxy": event.ego_is_proxy,
        "detector_name": event.detector_name,
        "detector_version": event.detector_version,
        "detector_config": dict(event.detector_config) if event.detector_config is not None else None,
    }
    job.status = "running"
    job.started_at = datetime.now(UTC)
    db.commit()
    return snapshot


def _generate_variant(db, job_id: str, snap: dict) -> None:
    source_xosc = (STORAGE_ROOT / snap["xosc_key"]).resolve() if snap["xosc_key"] else None
    logical_path = source_xosc.with_name("logical.json") if source_xosc else None
    root = STORAGE_ROOT.resolve()
    if logical_path is None or not logical_path.is_relative_to(root) or not logical_path.is_file():
        raise ValueError("Kịch bản nguồn thiếu dữ liệu logic.")
    logical = json.loads(logical_path.read_text(encoding="utf-8"))
    adjusted = apply_parameter_values(logical, snap["values"])
    child_event_id = str(uuid4())
    adjusted["event_id"] = child_event_id
    generated = generate_and_simulate(adjusted, find_esmini(ESMINI_BIN))
    if not generated.xosc or not generated.xodr:
        raise ValueError("Bộ sinh không tạo đủ file .xosc/.xodr.")

    # The scenario id is the job id so a crashed worker can find this directory.
    directory = Path("scenarios") / job_id
    artifact_dir = STORAGE_ROOT / directory
    artifact_dir.mkdir(parents=True, exist_ok=True)
    xosc_key = (directory / "scenario.xosc").as_posix()
    xodr_key = (directory / ROAD_FILE_NAME).as_posix()
    (STORAGE_ROOT / xosc_key).write_text(generated.xosc, encoding="utf-8")
    (STORAGE_ROOT / xodr_key).write_text(generated.xodr, encoding="utf-8")
    (artifact_dir / "logical.json").write_text(json.dumps(adjusted, ensure_ascii=False), encoding="utf-8")
    if generated.simulation.log:
        (artifact_dir / "simulation.log").write_text(generated.simulation.log, encoding="utf-8")
    if generated.simulation.trajectory is not None:
        (artifact_dir / "trajectory.json").write_text(
            json.dumps(generated.simulation.trajectory, allow_nan=False), encoding="utf-8")

    if db.scalar(select(Scenario.id).where(Scenario.id == snap["source_id"]).with_for_update()) is None:
        raise ValueError("Kịch bản nguồn không còn là bản nháp hợp lệ.")
    sequence = (db.scalar(
        select(func.count(Scenario.id)).where(Scenario.parent_scenario_id == snap["source_id"])
    ) or 0) + 1
    suffix = f"-V{sequence:02}"
    params = [{**parameter, "selected_value": snap["values"][parameter["key"]]}
              if parameter["key"] in snap["values"] else dict(parameter)
              for parameter in snap["parameters"]]
    event = Event(id=child_event_id, code=f"{snap['event_code']}{suffix}", run_id=snap["run_id"],
                  event_type=snap["event_type"], scene_id=snap["scene_id"],
                  start_time=snap["start_time"], end_time=snap["end_time"],
                  confidence=snap["confidence"], parameters=snap["event_parameters"],
                  track_ids=snap["track_ids"], ego_track_id=snap["ego_track_id"],
                  ego_is_proxy=snap["ego_is_proxy"], detector_name=snap["detector_name"],
                  detector_version=snap["detector_version"], detector_config=snap["detector_config"])
    db.add(event)
    variant = Scenario(id=job_id, code=f"{snap['source_code']}{suffix}", event_id=event.id,
                       run_id=snap["run_id"], parent_scenario_id=snap["source_id"],
                       variant_parameters=snap["values"], parameters=params,
                       # R51: tag xung đột theo esmini của chính biến thể, không chép của nguồn
                       tags=retag_conflict(list(snap["tags"]), generated.simulation.conflict_level,
                                           bool(adjusted.get("ego_synthetic"))),
                       conflict_level=generated.simulation.conflict_level,
                       min_ttc=generated.simulation.min_ttc,
                       xosc_key=xosc_key, xodr_key=xodr_key,
                       xml_status=generated.simulation.xml_status, sim_status=generated.simulation.sim_status,
                       rmse_longitudinal=generated.simulation.rmse_longitudinal,
                       rmse_lateral=generated.simulation.rmse_lateral,
                       failure_reason=generated.simulation.failure_reason,
                       physics_checks=generated.simulation.physics,   # R14a: biến thể cũng có kết quả kiểm tra vật lý
                       physics_status=generated.simulation.physics["status"] if generated.simulation.physics else "unknown")
    db.add(variant)
    db.flush()
    job = _locked_variant_job(db, job_id)
    if job is None or job.status != "running":
        raise RuntimeError("variant job is no longer running")
    job.scenario_id = variant.id
    job.status = "succeeded"
    job.finished_at = datetime.now(UTC)
    db.commit()


@celery_app.task(name="scenariominer.process_scenario_variant", acks_late=False)
def process_scenario_variant(job_id: str):
    """Generate and validate one variant without modifying its source scenario."""
    ensure_schema()
    with SessionLocal() as db:
        try:
            claimed = _claim_variant_job(db, job_id)
        except Exception as exc:
            logger.exception("Scenario variant claim failed: %s", job_id)
            db.rollback()
            _mark_variant_failed(
                db, job_id,
                f"Không tạo được kịch bản mới ({type(exc).__name__}). Kịch bản nguồn vẫn được giữ nguyên.")
            return
        if claimed is None:
            return
        try:
            _generate_variant(db, job_id, claimed)
        except Exception as exc:
            logger.exception("Scenario variant generation failed: %s", job_id)
            db.rollback()
            remove_variant_artifacts(job_id)
            _mark_variant_failed(
                db, job_id,
                f"Không tạo được kịch bản mới ({type(exc).__name__}). Kịch bản nguồn vẫn được giữ nguyên.")

def make_xosc(code: str, event_type: str) -> str:
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<OpenSCENARIO><FileHeader revMajor="1" revMinor="0" date="{datetime.now(UTC).isoformat()}" description="ScenarioMiner MOCK {event_type}" author="ScenarioMiner"/><ParameterDeclarations/><CatalogLocations/><RoadNetwork/><Entities/><Storyboard/></OpenSCENARIO>'''


def _write(rel: Path, name: str, content: str) -> str:
    key = (rel / name).as_posix()
    (STORAGE_ROOT / key).write_text(content, encoding="utf-8")
    return key


@celery_app.task(bind=True, max_retries=2, name="scenariominer.process_run")
def process_run(self, run_id: str):
    ensure_schema()
    db = SessionLocal()
    run = db.get(Run, run_id)
    if not run or run.status in {"succeeded", "failed"}:
        db.close()
        return
    run.status, run.progress, run.step = "running", 5, "read"
    db.commit()

    def progress(step, value):
        run.step, run.progress = step, value
        db.commit()

    try:
        # Run giữ adapter đã chọn lúc tạo (MOCK_PIPELINE); mock không đọc dataset_path.
        result = get_pipeline(bool(run.is_mock)).run(
            run_id=run.id, dataset=run.dataset, dataset_path=run.dataset_path_ref,
            max_scenes=run.max_scenes, event_types=run.event_types, progress=progress,
            detector_baseline=run.detector_baseline or "rule")
        run.scene_count = result.scene_count
        run.processing_seconds = result.processing_seconds
        run.ml_rejected_count = result.ml_rejected
        if result.geometry_rejected is not None:          # R55; mock không có bản đồ AV2
            run.geometry_rejected_count = len(result.geometry_rejected)
            if result.geometry_rejected:
                rel = Path("runs") / run.id
                (STORAGE_ROOT / rel).mkdir(parents=True, exist_ok=True)
                _write(rel, "geometry_rejected.json", json.dumps(result.geometry_rejected, ensure_ascii=False))
        if not run.is_mock and run.town05_validation_mode != "disabled":
            def admission_progress(checked, total, reasons):
                run.town05_validation_mode = "preflight"
                run.town05_status = "preflight_checking"
                run.town05_candidate_count, run.town05_checked_count = total, checked
                run.town05_filtered_count = sum(reason["count"] for reason in reasons)
                run.town05_filter_reasons = reasons
                run.step, run.progress = "generate_and_sim", 90 + int(9 * checked / max(total, 1))
                db.commit()

            admit_town05(run.id, result, admission_progress)
            run.processing_seconds = result.processing_seconds
            run.town05_status = "preflight_passed"
        for index, item in enumerate(result.events, 1):
            event = Event(code=f"EVT-{run.code[-4:]}-{index:03}", run_id=run.id,
                          event_type=item.event_type, scene_id=item.scene_id,
                          start_time=item.start_time, end_time=item.end_time,
                          confidence=item.confidence, parameters=item.parameters,
                          track_ids=item.track_ids or None, ego_track_id=item.ego_track_id,
                          ego_is_proxy=item.ego_is_proxy, detector_name=item.detector_name,
                          detector_version=item.detector_version, detector_config=item.detector_config)
            db.add(event)
            db.flush()
            scenario_id = str(uuid4())
            scenario_code = f"SCN-{run.code[-4:]}-{index:03}"
            rel = Path("scenarios") / scenario_id
            (STORAGE_ROOT / rel).mkdir(parents=True, exist_ok=True)
            scenario = Scenario(id=scenario_id, code=scenario_code, event_id=event.id, run_id=run.id,
                                parameters=item.parameters, tags=list(item.tags))
            if run.is_mock:
                scenario.xosc_key = _write(rel, "scenario.xosc", make_xosc(scenario_code, item.event_type))
            else:
                keys = {name: _write(rel, name, content) for name, content in iter_artifacts(item)}
                scenario.xosc_key = keys.get("scenario.xosc")
                scenario.xodr_key = keys.get("straight_road.xodr")
                if item.logical is not None:
                    _write(rel, "logical.json", json.dumps(item.logical, ensure_ascii=False))
                sim = item.simulation
                if sim is not None:
                    scenario.xml_status, scenario.sim_status = sim.xml_status, sim.sim_status
                    scenario.rmse_longitudinal, scenario.rmse_lateral = sim.rmse_longitudinal, sim.rmse_lateral
                    scenario.failure_reason = sim.failure_reason
                    scenario.physics_checks = sim.physics
                    scenario.physics_status = sim.physics["status"] if sim.physics else "unknown"
                    scenario.conflict_level, scenario.min_ttc = sim.conflict_level, sim.min_ttc
            db.add(scenario)
        if result.scene_errors:
            rel = Path("runs") / run.id
            (STORAGE_ROOT / rel).mkdir(parents=True, exist_ok=True)
            _write(rel, "scene_errors.json", json.dumps(
                [{"scene_id": e.scene_id, "reason": e.reason} for e in result.scene_errors], ensure_ascii=False))
            run.error_summary = f"{len(result.scene_errors)} scene không đọc được; xem lý do trong chi tiết Run."
        run.event_count = len(result.events)
        run.status, run.step, run.progress = "succeeded", "done", 100
        run.finished_at = datetime.now(UTC)
        db.commit()
    except Exception as exc:
        db.rollback()
        run = db.get(Run, run_id)
        detail = str(exc) if isinstance(exc, PipelineError) else type(exc).__name__
        run.status, run.error_summary = "failed", f"Pipeline failed: {detail}"
        if not run.is_mock and run.town05_status == "preflight_checking":
            run.town05_status = "preflight_failed"
        run.finished_at = datetime.now(UTC)
        db.commit()
        if not isinstance(exc, PipelineError):   # lỗi dữ liệu/đầu vào không retry (R32)
            raise
    finally:
        db.close()
