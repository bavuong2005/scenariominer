"""R50: fast, real Town05 preflight before publishing any Event/Scenario."""

import json
import math
import time
from collections import Counter
from datetime import UTC, datetime
from uuid import uuid4

from .carla_endpoint import admission_endpoint
from .config import STORAGE_ROOT
from .pipeline import PipelineError, iter_artifacts
from .pipeline_core import CARLA_UNSUPPORTED_TYPES
from .pipeline_core.carla_review import TOWN, CarlaReviewError, preflight_carla
from .pipeline_core.generate import scrub_paths
from .pipeline_core.xosc_gen import ROAD_FILE_NAME

POLICY = "town05-preflight/1"
INFRA_ERROR = "CARLA_ADMISSION_UNAVAILABLE"
SKIPPED = {"TOWN05_TYPE_UNSUPPORTED": "Loại tình huống chưa có bản CARLA; bỏ qua preflight Town05 (R59)."}
MESSAGES = {
    "TOWN05_INPUT_MISSING": "Không có đủ .xosc, .xodr hoặc thời lượng hợp lệ để kiểm chứng Town05.",
    "TOWN05_COMPILE_FAILED": "Không ánh xạ/chuyển được kịch bản sang Town05 cho ScenarioRunner.",
    "TOWN05_ACTOR_INIT_FAILED": "Không khởi tạo được Ego/Actor tại vị trí Init trên Town05.",
    "TOWN05_RUNTIME_FAILED": "Kịch bản không chạy tới trạng thái hoàn tất trong Town05 preflight.",
}


def _write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2), encoding="utf-8")


def _reason(exc, directory):
    # A loader/runtime message alone does NOT prove malformed XML.
    log = directory / "carla.log"
    if log.is_file():
        with log.open("rb") as stream:
            stream.seek(max(0, log.stat().st_size - 131072))
            tail = stream.read().decode("utf-8", errors="replace").lower()
        if any(marker in tail for marker in (
            "modulenotfounderror:", "importerror:", "connection refused", "connection reset",
            "failed to connect", "rpc::rpc_error", "time-out of", "timeout while connecting",
        )):
            return INFRA_ERROR
        if any(marker in tail for marker in (
            "not all actors were spawned", "unable to add actors", "unable to spawn", "failed to spawn",
        )):
            return "TOWN05_ACTOR_INIT_FAILED"
    if exc.code == "TOWN05_PLACEMENT_FAILED":
        return "TOWN05_COMPILE_FAILED"
    return exc.code if exc.code in MESSAGES else "TOWN05_RUNTIME_FAILED"


def _sanitize_log(directory):
    path = directory / "carla.log"
    if not path.is_file():
        return
    with path.open("rb") as stream:
        stream.seek(max(0, path.stat().st_size - 65536))
        content = stream.read().decode("utf-8", errors="replace")
    path.write_text(scrub_paths(content)[-16384:], encoding="utf-8")


def admit_town05(run_id, result, progress):
    """Filter candidate-specific failures; infrastructure errors abort publication.

    `progress(checked, total, reasons)` is committed by the caller. All accepted
    candidates stay in memory until the entire gate has completed successfully.
    Preflight deliberately does not invoke the media renderer or physics evaluator.
    """
    started = time.monotonic()
    attempt = STORAGE_ROOT / "runs" / run_id / "town05" / str(uuid4())
    attempt.mkdir(parents=True, exist_ok=True)
    report = {"policy": POLICY, "map": TOWN, "carla_version": "0.9.16", "status": "checking", "candidates": []}
    counts = Counter()
    kept = []
    total = len(result.events)

    def reasons():
        return [{"code": code, "message": MESSAGES[code], "count": count} for code, count in sorted(counts.items())]

    def record(row):
        report["candidates"].append(row)
        _write_json(attempt / "admission.json", report)
        progress(len(report["candidates"]), total, reasons())

    progress(0, total, [])
    _write_json(attempt / "admission.json", report)
    for index, item in enumerate(result.events, 1):
        candidate_started = time.monotonic()
        directory = attempt / f"{index:05}"
        inputs = directory / "inputs"
        inputs.mkdir(parents=True)
        row = dict(candidate=index, scene_id=item.scene_id, event_type=item.event_type,
                   track_ids=item.track_ids, source_event_id=(item.logical or {}).get("event_id"),
                   started_at=datetime.now(UTC).isoformat())
        try:
            duration = float((item.logical or {}).get("duration", 0))
        except (TypeError, ValueError):
            duration = 0
        if item.event_type in CARLA_UNSUPPORTED_TYPES:
            # R59: giữ event (esmini đã đạt), không tính vào số bị lọc.
            kept.append(item)
            row.update(status="skipped", code="TOWN05_TYPE_UNSUPPORTED", message=SKIPPED["TOWN05_TYPE_UNSUPPORTED"],
                       elapsed_seconds=round(time.monotonic() - candidate_started, 3),
                       finished_at=datetime.now(UTC).isoformat())
            _write_json(directory / "result.json", row)
            record(row)
            continue
        if not item.xosc or not item.xodr or not math.isfinite(duration) or duration <= 0:
            code = "TOWN05_INPUT_MISSING"
        else:
            for name, content in iter_artifacts(item):
                (inputs / name).write_text(content, encoding="utf-8")
            _write_json(inputs / "logical.json", item.logical)
            try:
                with admission_endpoint(run_id, directory):
                    evidence = preflight_carla(inputs / "scenario.xosc", inputs / ROAD_FILE_NAME,
                                               duration, directory)
            except CarlaReviewError as exc:
                code = _reason(exc, directory)
                _sanitize_log(directory)
                if exc.infrastructure or code == INFRA_ERROR:
                    message = (scrub_paths(str(exc)) if exc.infrastructure
                               else "ScenarioRunner thiếu thư viện hoặc không kết nối được CARLA.")
                    report["status"] = "failed"
                    row.update(status="error", code=INFRA_ERROR, message=message,
                               elapsed_seconds=round(time.monotonic() - candidate_started, 3),
                               finished_at=datetime.now(UTC).isoformat())
                    report["candidates"].append(row)
                    _write_json(attempt / "admission.json", report)
                    raise PipelineError(f"{INFRA_ERROR}: {message}") from exc
            except OSError as exc:
                report["status"] = "failed"
                row.update(status="error", code=INFRA_ERROR,
                           message="Không đọc/ghi được bằng chứng preflight Town05.",
                           elapsed_seconds=round(time.monotonic() - candidate_started, 3),
                           finished_at=datetime.now(UTC).isoformat())
                report["candidates"].append(row)
                _write_json(attempt / "admission.json", report)
                raise PipelineError(f"{INFRA_ERROR}: Không lưu được bằng chứng preflight Town05.") from exc
            else:
                code = None
                _sanitize_log(directory)
                _write_json(directory / "preflight.json", evidence)
                kept.append(item)
        row.update(status="filtered" if code else "passed", code=code,
                    message=MESSAGES.get(code), elapsed_seconds=round(time.monotonic() - candidate_started, 3),
                    finished_at=datetime.now(UTC).isoformat())
        if code:
            counts[code] += 1
        _write_json(directory / "result.json", row)
        record(row)
    report.update(status="passed", kept_count=len(kept), filtered_count=sum(counts.values()),
                  skipped_count=sum(1 for r in report["candidates"] if r.get("status") == "skipped"),
                   elapsed_seconds=round(time.monotonic() - started, 3), reasons=reasons())
    _write_json(attempt / "admission.json", report)
    result.events = kept
    result.town05_filtered = sum(counts.values())
    result.town05_filter_reasons = reasons()
    result.processing_seconds = round((result.processing_seconds or 0) + time.monotonic() - started, 2)
