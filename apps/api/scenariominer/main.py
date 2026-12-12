import json
import os
import shutil
import stat
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload
from starlette.background import BackgroundTask

from .auth import SESSION_COOKIE_NAME, bootstrap_accounts, create_session, public_user, token_digest, verify_password
from .config import (
    AUTH_COOKIE_SECURE,
    AUTH_SESSION_HOURS,
    AV2_DATA_ROOT,
    CANDIDATE_MODEL_PATH,
    CARLA_REVIEW_ENABLED,
    DEMO_AUTH,
    ESMINI_BIN,
    INTERNAL_DATA_ROOT,
    MOCK_PIPELINE,
    STORAGE_ROOT,
)
from .db import SessionLocal, ensure_schema
from .models import (
    AuthSession,
    AuthUser,
    Event,
    ParameterAssist,
    Review,
    ReviewSimulation,
    Run,
    Scenario,
    ScenarioVariantJob,
)
from .param_assist import criticality as assist_criticality
from .param_assist import derived as assist_derived
from .param_assist import llm as assist_llm
from .param_assist.tools import NotEligibleError
from .pipeline import AV2_SPLITS, LOG_TRACKS_FILE, TRAJECTORY_FILE, revalidate
from .pipeline_core import BATCH_EVENT_TYPES, CARLA_UNSUPPORTED_TYPES
from .pipeline_core import EVENT_TYPES as _ALL_EVENT_TYPES
from .pipeline_core.carla_review import CAMERA_FILES, CONTROLLER_FILE, CONTROLLER_MODULE, compile_carla_xosc
from .pipeline_core.logical import GENERATOR_CFG
from .pipeline_core.variants import (
    allowed_range_for_observed,
    apply_parameter_values,
    editable_parameter_keys,
    load_variant_bounds,
    parameter_bounds,
)
from .pipeline_core.xodr_lanes import road_lanes
from .pipeline_core.xosc_gen import ROAD_FILE_NAME
from .review_simulations import ACTIVE_STATUSES, expire_job, job_directory
from .service_health import read_services
from .worker import discard_unclaimed_variant_job, process_review_simulation, process_run, process_scenario_variant

app = FastAPI(title="ScenarioMiner API", version="0.1.0")
# Web on another machine uses that machine's LAN address, not localhost.
_LAN_ORIGIN = (
    r"https?://(localhost|127\.0\.0\.1|"
    r"192\.168\.\d{1,3}\.\d{1,3}|"
    r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    r"172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3})"
    r"(:\d+)?"
)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
                   allow_origin_regex=_LAN_ORIGIN,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["Content-Disposition"])   # web đọc tên file .zip
EVENT_TYPES = set(_ALL_EVENT_TYPES)


def _require_batch_type(source: Scenario, what: str = "variant") -> None:
    """R59: lô biến thể và trợ lý LLM chỉ có mô hình nhanh cho ba loại cũ."""
    kind = source.event.event_type
    if kind in BATCH_EVENT_TYPES:
        return
    if what == "assist":
        raise HTTPException(409, detail={"code": "ASSIST_TYPE_UNSUPPORTED",
                                         "message": "Trợ lý tham số chưa hỗ trợ loại tình huống này."})
    raise HTTPException(409, detail={"code": "VARIANT_TYPE_UNSUPPORTED",
                                     "message": "Lô biến thể chưa hỗ trợ loại tình huống này. Hãy sinh từng biến thể."})


class RunCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    dataset: Literal["av2_val", "av2_train", "custom"]
    dataset_path: str | None = None
    max_scenes: int = Field(default=50, ge=1)
    event_types: list[str]
    # R1a: "rule_ml" = luật nới lỏng + model ML, "rule" = detector luật. Trống: rule_ml khi máy chủ có model.
    detector_baseline: Literal["rule", "rule_ml"] | None = None
    preflight_enabled: bool = False


class LoginInput(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class ScenarioUpdate(BaseModel):
    # R63: trường lạ (vd. `parameter_values`) trả 422, không im lặng trả 200 mà không đổi gì.
    model_config = ConfigDict(extra="forbid")

    tags: list[str] | None = None
    parameters: list[dict] | None = None


class ScenarioVariantInput(BaseModel):
    values: dict[str, float]


class ScenarioVariantBatchInput(BaseModel):
    # R51: không ràng buộc thì chọn theo mức nguy hiểm, 1–50 biến thể; có ràng buộc (R46) thì 5–10.
    count: int = Field(default=10, ge=assist_criticality.COUNT_MIN, le=assist_criticality.COUNT_MAX)
    # R46 cách A: có ràng buộc thì lô lọc ứng viên bằng mô hình nhanh và chọn đều theo đại lượng mục tiêu.
    constraints: list[dict] | None = None
    relax: list[str] | None = None
    # R52: các bộ engineer đã tick từ `variants/suggest`; không đi cùng count/constraints/relax.
    items: list["PickedVariant"] | None = None


class PickedVariant(BaseModel):
    values: dict[str, float]


class ScenarioVariantSuggestInput(BaseModel):
    # R52: gợi ý trước khi sinh. Không ràng buộc: 1–50 (R51); có ràng buộc: 1–10 (R46 cách A).
    count: int = Field(default=10, ge=assist_criticality.COUNT_MIN, le=assist_criticality.COUNT_MAX)
    constraints: list[dict] | None = None
    relax: list[str] | None = None


ScenarioVariantBatchInput.model_rebuild()


class ParameterAssistInput(BaseModel):
    prompt: str = Field(min_length=1, max_length=assist_llm.MAX_GOAL_CHARS)


class ReviewInput(BaseModel):
    decision: Literal["approve", "request_changes", "reject"]
    comment: str | None = None


class ReviewSimulationInput(BaseModel):
    simulator: Literal["esmini", "carla", "carla_opendrive"]


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _unauthorized():
    return HTTPException(401, detail={"code": "UNAUTHORIZED", "message": "Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại."})


def _bearer_token(authorization: str | None) -> str | None:
    scheme, _, token = (authorization or "").partition(" ")
    return token if scheme.lower() == "bearer" else None


def current_user(
    authorization: str | None = Header(default=None),
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict:
    token = _bearer_token(authorization)
    if DEMO_AUTH and token in {"demo-engineer", "demo-reviewer"}:
        role = "engineer" if token == "demo-engineer" else "reviewer"
        name = "Scenario Engineer" if role == "engineer" else "Scenario Reviewer"
        return {"id": token, "username": token, "role": role, "name": name}

    credential = token or session_cookie
    if not credential:
        raise _unauthorized()
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == token_digest(credential)))
    now = datetime.now(UTC)
    if session is None or session.revoked_at is not None:
        raise _unauthorized()
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        raise _unauthorized()
    user = db.get(AuthUser, session.user_id)
    if user is None or not user.is_active:
        raise _unauthorized()
    return public_user(user)


def require_role(role: str):
    def check(user=Depends(current_user)):
        if user["role"] != "admin" and user["role"] != role:
            raise HTTPException(403, detail={"code": "FORBIDDEN_ROLE", "message": "Bạn không có quyền thực hiện thao tác này."})
        return user
    return check


@app.on_event("startup")
def startup():
    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
    ensure_schema()
    if not DEMO_AUTH:
        bootstrap_accounts()


@app.post("/api/v1/auth/login")
def login(payload: LoginInput, response: Response, db: Session = Depends(get_db)):
    username = payload.username.strip().lower()
    user = db.scalar(select(AuthUser).where(AuthUser.username == username))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, detail={"code": "UNAUTHORIZED", "message": "Tên đăng nhập hoặc mật khẩu không đúng."})
    token = create_session(db, user)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=AUTH_SESSION_HOURS * 60 * 60,
        httponly=True,
        secure=AUTH_COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    return {"user": public_user(user)}


@app.get("/api/v1/auth/me")
@app.get("/api/v1/me", include_in_schema=False)
def me(user=Depends(current_user)):
    return user


@app.post("/api/v1/auth/logout")
def logout(
    response: Response,
    authorization: str | None = Header(default=None),
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
    user=Depends(current_user),
):
    credential = _bearer_token(authorization) or session_cookie
    if credential:
        db.execute(update(AuthSession).where(
            AuthSession.token_hash == token_digest(credential),
            AuthSession.user_id == user["id"],
            AuthSession.revoked_at.is_(None),
        ).values(revoked_at=datetime.now(UTC)))
        db.commit()
    response.delete_cookie(
        key=SESSION_COOKIE_NAME, path="/", httponly=True,
        secure=AUTH_COOKIE_SECURE, samesite="lax",
    )
    return {"ok": True}


def _parameters_with_policy(event_type: str, parameters: list[dict] | None, policy: dict | None = None) -> list[dict]:
    # Đọc variant_bounds.json một lần cho cả danh sách tham số (trước đây mỗi tham số đọc hai lần).
    policy = load_variant_bounds() if policy is None else policy
    out = []
    for item in parameters or []:
        enriched = dict(item)
        bounds = parameter_bounds(event_type, item.get("key", ""), policy)
        if bounds is not None:
            enriched["policy_min"], enriched["policy_max"] = bounds
        obs = item.get("observed")
        if obs is not None and not isinstance(obs, bool):
            try:
                allowed_lo, allowed_hi = allowed_range_for_observed(
                    event_type, item.get("key", ""), float(obs), str(item.get("unit") or ""), bounds=policy,
                )
                enriched["allowed_min"], enriched["allowed_max"] = allowed_lo, allowed_hi
            except (TypeError, ValueError):
                pass
        out.append(enriched)
    return out


def scenario_dict(s: Scenario, e: Event | None = None, policy: dict | None = None):
    """`policy`: variant_bounds đã đọc sẵn, để endpoint danh sách chỉ đọc file một lần mỗi request."""
    e = e or s.event
    is_mock = bool(e.run.is_mock)
    return {"id": s.id, "code": s.code, "event_id": s.event_id, "event_code": e.code, "run_id": s.run_id,
            "event_type": e.event_type, "scene_id": e.scene_id, "start_time": e.start_time,
            "end_time": e.end_time, "confidence": e.confidence, "status": s.status,
            "parent_scenario_id": s.parent_scenario_id, "variant_parameters": s.variant_parameters,
            "tags": s.tags or [], "parameters": _parameters_with_policy(e.event_type, s.parameters, policy), "xml_status": s.xml_status,
            "sim_status": s.sim_status, "sim_dirty": s.sim_dirty,
            "rmse_longitudinal": s.rmse_longitudinal, "rmse_lateral": s.rmse_lateral,
            "physics_status": s.physics_status or "unknown", "physics_checks": s.physics_checks,
            "conflict_level": s.conflict_level, "min_ttc": s.min_ttc,
            "clip_start": max((e.start_time or 0.0) - GENERATOR_CFG["PRE"], 0.0),
            "failure_reason": s.failure_reason, "can_submit": s.xml_status == "valid" and s.sim_status == "passed" and not s.sim_dirty and s.status in {"draft", "changes_requested"},
            "is_mock": is_mock, "ego_track_id": e.ego_track_id, "ego_is_proxy": e.ego_is_proxy,
            "can_download": not is_mock and s.status == "approved" and s.sim_status == "passed"}


def run_dict(run: Run):
    return {"id": run.id, "code": run.code, "name": run.name, "dataset": run.dataset,
            "status": run.status, "step": run.step, "progress": run.progress,
            "scene_count": run.scene_count, "event_count": run.event_count,
            "error_summary": run.error_summary, "notes": run.notes,
            "created_at": run.created_at, "finished_at": run.finished_at, "is_mock": run.is_mock,
            "detector_baseline": run.detector_baseline or "rule", "ml_rejected_count": run.ml_rejected_count,
            "geometry_rejected_count": run.geometry_rejected_count,
            "town05_validation_mode": run.town05_validation_mode,
            "town05_status": run.town05_status, "town05_candidate_count": run.town05_candidate_count,
            "town05_checked_count": run.town05_checked_count,
            "town05_filtered_count": run.town05_filtered_count or 0,
            "town05_filter_reasons": run.town05_filter_reasons or []}


def candidate_model_available() -> bool:
    """Luật nới lỏng + ML chỉ chạy khi máy chủ có file model (R1a). Nạp và kiểm tra nội dung do worker làm."""
    return CANDIDATE_MODEL_PATH is not None and (CANDIDATE_MODEL_PATH / "meta.json").is_file()


def resolve_dataset_path(dataset: str, value: str | None):
    if dataset == "custom" and not value:
        raise HTTPException(400, detail={"code": "DATASET_PATH_REQUIRED", "message": "Hãy nhập thư mục dataset nội bộ."})
    if not value:
        return None
    root = INTERNAL_DATA_ROOT if dataset == "custom" else AV2_DATA_ROOT
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root):
        raise HTTPException(400, detail={"code": "DATASET_PATH_INVALID", "message": "Thư mục dataset không hợp lệ."})
    return resolved.relative_to(root).as_posix()


@app.get("/health")
def health():
    return {"status": "ok", "pipeline_mode": "mock" if MOCK_PIPELINE else "real",
            "candidate_model_available": candidate_model_available()}


@app.get("/health/services")
def service_health():
    return read_services(CARLA_REVIEW_ENABLED)


@app.post("/api/v1/runs", status_code=202)
def create_run(payload: RunCreate, db: Session = Depends(get_db), user=Depends(require_role("engineer"))):
    if not payload.event_types or not set(payload.event_types) <= EVENT_TYPES:
        raise HTTPException(422, detail={"code": "NO_EVENT_TYPES", "message": "Hãy chọn ít nhất một loại tình huống hợp lệ."})
    if payload.dataset == "custom" and not MOCK_PIPELINE:
        # Chưa có DatasetRegistration => không nguồn nội bộ nào được xác thực (R8, R26b).
        raise HTTPException(403, detail={"code": "DATASET_ACCESS_DENIED", "message": "Bạn không có quyền truy cập dataset này."})
    baseline = payload.detector_baseline or (
        "rule_ml" if candidate_model_available() and not MOCK_PIPELINE else "rule")
    if baseline == "rule_ml" and not candidate_model_available():
        raise HTTPException(409, detail={"code": "ML_MODEL_UNAVAILABLE",
                                         "message": "Máy chủ chưa có model ML. Hãy dùng detector luật."})
    if not MOCK_PIPELINE and payload.preflight_enabled and not CARLA_REVIEW_ENABLED:
        raise HTTPException(503, detail={"code": "CARLA_ADMISSION_UNAVAILABLE",
                                         "message": "Pipeline thật cần worker CARLA để kiểm chứng Town05."})
    path_ref = resolve_dataset_path(payload.dataset, payload.dataset_path)
    run = Run(code=f"RUN-{uuid4().hex[:8].upper()}", name=payload.name, dataset=payload.dataset,
              dataset_path_ref=path_ref, max_scenes=payload.max_scenes,
              event_types=payload.event_types, status="queued", step="read", progress=0,
              is_mock=MOCK_PIPELINE, detector_baseline=baseline,
              town05_validation_mode="preflight" if payload.preflight_enabled else "disabled")
    db.add(run)
    db.commit()
    try:
        job = (process_run.delay(run.id) if run.is_mock or not payload.preflight_enabled
               else process_run.apply_async(args=[run.id], queue="carla-review"))
        run.queue_job_id = job.id
        db.commit()
    except Exception:
        run.status, run.error_summary = "failed", "Queue unavailable"
        db.commit()
        raise HTTPException(503, detail={"code": "QUEUE_UNAVAILABLE", "message": "Chưa thể đưa lần chạy vào hàng đợi."})
    return run_dict(run)


@app.get("/api/v1/runs")
def list_runs(limit: int = 50, db: Session = Depends(get_db), _=Depends(current_user)):
    rows = db.scalars(select(Run).order_by(Run.created_at.desc()).limit(min(limit, 200))).all()
    return [run_dict(row) for row in rows]


@app.get("/api/v1/runs/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db), _=Depends(current_user)):
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(404, detail={"code": "RUN_NOT_FOUND", "message": "Không tìm thấy lần chạy."})
    return run_dict(run)


@app.patch("/api/v1/runs/{run_id}")
def update_run(run_id: str, body: dict, db: Session = Depends(get_db), _=Depends(current_user)):
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(404, detail="Run not found")
    if set(body) - {"notes"}:
        raise HTTPException(400, detail="Only notes may be updated")
    run.notes = str(body.get("notes", ""))[:4000]
    db.commit()
    return run_dict(run)


@app.get("/api/v1/runs/{run_id}/events")
def run_events(run_id: str, event_type: str | None = None, q: str | None = None,
               db: Session = Depends(get_db), _=Depends(current_user)):
    query = select(Event).where(Event.run_id == run_id).options(selectinload(Event.run), selectinload(Event.scenario))
    if event_type:
        query = query.where(Event.event_type == event_type)
    rows = db.scalars(query.order_by(Event.code)).all()
    policy = load_variant_bounds()
    if q:
        rows = [e for e in rows if q.lower() in e.code.lower() or (e.scenario and q.lower() in e.scenario.code.lower())]
    return [{"event": {"id": e.id, "code": e.code, "event_type": e.event_type,
                       "scene_id": e.scene_id, "start_time": e.start_time,
                       "end_time": e.end_time, "confidence": e.confidence},
             "scenario": scenario_dict(e.scenario, e, policy) if e.scenario else None} for e in rows]


@app.get("/api/v1/scenarios/{scenario_id}")
def get_scenario(scenario_id: str, db: Session = Depends(get_db), _=Depends(current_user)):
    s = db.get(Scenario, scenario_id)
    if not s:
        raise HTTPException(404, detail="Scenario not found")
    return scenario_dict(s)


@app.post("/api/v1/scenarios/{scenario_id}/variants", status_code=202)
def create_scenario_variant(scenario_id: str, body: ScenarioVariantInput, db: Session = Depends(get_db),
                            user=Depends(require_role("engineer"))):
    source = db.get(Scenario, scenario_id)
    if source is None:
        raise HTTPException(404, detail={"code": "SCENARIO_NOT_FOUND", "message": "Không tìm thấy kịch bản nguồn."})
    if source.status != "draft":
        raise HTTPException(409, detail={"code": "VARIANT_SOURCE_NOT_DRAFT", "message": "Chỉ tạo biến thể từ kịch bản Bản nháp."})
    if source.event.run.is_mock:
        raise HTTPException(409, detail={"code": "MOCK_VARIANT_UNSUPPORTED", "message": "Run demo không có dữ liệu logic để sinh biến thể. Hãy dùng Run pipeline thật."})
    original_xosc = _stored_xosc(source)
    logical_path = original_xosc.with_name("logical.json") if original_xosc else None
    if logical_path is None or not logical_path.is_file():
        raise HTTPException(409, detail={"code": "VARIANT_SOURCE_MISSING", "message": "Kịch bản nguồn thiếu dữ liệu logic để tạo biến thể."})
    try:
        logical = json.loads(logical_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(409, detail={"code": "VARIANT_SOURCE_MISSING", "message": "Không đọc được dữ liệu logic của kịch bản nguồn."}) from exc

    source_parameters = {parameter["key"]: parameter for parameter in (source.parameters or [])}
    allowed = editable_parameter_keys(source.event.event_type) & set(source_parameters)
    if set(body.values) != allowed:
        raise HTTPException(422, detail={"code": "VARIANT_PARAMETERS_INCOMPLETE", "message": "Hãy nhập đủ các giá trị có thể điều chỉnh; chỉ số đo từ log được tính lại sau kiểm chứng."})
    for key, value in body.values.items():
        parameter = source_parameters[key]
        lo, hi = float(parameter["range_min"]), float(parameter["range_max"])
        if not lo <= value <= hi:
            raise HTTPException(422, detail={"code": "VARIANT_VALUE_OUT_OF_RANGE", "message": f"Giá trị {parameter['label']} phải nằm trong khoảng Min–Max ({lo}–{hi} {parameter['unit']})."})
    try:
        apply_parameter_values(logical, body.values)
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(422, detail={"code": "VARIANT_PARAMETERS_INVALID", "message": str(exc)}) from exc

    job = ScenarioVariantJob(source_scenario_id=source.id, requested_by=user["id"], values=body.values)
    db.add(job)
    db.commit()
    try:
        process_scenario_variant.delay(job.id)
    except Exception as exc:
        claimed_status = discard_unclaimed_variant_job(db, job.id)
        if claimed_status is None:
            raise HTTPException(503, detail={"code": "VARIANT_QUEUE_UNAVAILABLE", "message": "Chưa thể đưa yêu cầu sinh kịch bản vào hàng đợi."}) from exc
        return {"id": job.id, "status": claimed_status}
    return {"id": job.id, "status": job.status}


@app.post("/api/v1/scenarios/{scenario_id}/variants/batch", status_code=202)
def create_scenario_variant_batch(scenario_id: str, body: ScenarioVariantBatchInput, db: Session = Depends(get_db),
                                  user=Depends(require_role("engineer"))):
    source = db.get(Scenario, scenario_id)
    if source is None:
        raise HTTPException(404, detail={"code": "SCENARIO_NOT_FOUND", "message": "Không tìm thấy kịch bản nguồn."})
    if source.status != "draft":
        raise HTTPException(409, detail={"code": "VARIANT_SOURCE_NOT_DRAFT", "message": "Chỉ tạo biến thể từ kịch bản Bản nháp."})
    if source.event.run.is_mock:
        raise HTTPException(409, detail={"code": "MOCK_VARIANT_UNSUPPORTED", "message": "Run demo không có dữ liệu logic để sinh biến thể. Hãy dùng Run pipeline thật."})
    _require_batch_type(source)
    original_xosc = _stored_xosc(source)
    logical_path = original_xosc.with_name("logical.json") if original_xosc else None
    if logical_path is None or not logical_path.is_file():
        raise HTTPException(409, detail={"code": "VARIANT_SOURCE_MISSING", "message": "Kịch bản nguồn thiếu dữ liệu logic để tạo biến thể."})
    selection = None
    try:
        logical = json.loads(logical_path.read_text(encoding="utf-8"))
        if body.items is not None:
            sampled, selection = _picked_batch(logical, source.parameters or [], body)
        elif body.constraints:
            if not 5 <= body.count <= assist_derived.BATCH_SIZE:
                raise ValueError(f"Lô theo ràng buộc cần 5–{assist_derived.BATCH_SIZE} biến thể.")
            sampled, selection = _select_constrained_batch(logical, source.parameters or [], body)
        else:
            sampled, selection = _select_criticality_batch(db, source, logical, body.count)
    except KeyError as exc:
        raise HTTPException(422, detail={"code": "VARIANT_PARAMETERS_INCOMPLETE", "message": exc.args[0]}) from exc
    except (OSError, ValueError) as exc:
        raise HTTPException(422, detail={"code": "VARIANT_BATCH_INVALID", "message": str(exc)}) from exc

    batch_id = str(uuid4())
    jobs_out = []
    for item in sampled["accepted"]:
        meta = item.get("selection")
        job = ScenarioVariantJob(source_scenario_id=source.id, requested_by=user["id"], values=item["values"],
                                 batch_id=batch_id, selection=meta)
        db.add(job)
        db.commit()
        try:
            process_scenario_variant.delay(job.id)
            status = job.status
        except Exception as exc:
            status = discard_unclaimed_variant_job(db, job.id)
            if status is None:
                raise HTTPException(503, detail={"code": "VARIANT_QUEUE_UNAVAILABLE", "message": "Chưa thể đưa yêu cầu sinh kịch bản vào hàng đợi."}) from exc
        row = {"id": job.id, "status": status, "values": item["values"]}
        if meta:
            row.update({k: meta[k] for k in ("predicted_level", "predicted_min_ttc", "widened")})
        jobs_out.append(row)

    out = {
        "batch_id": batch_id,
        "requested": sampled["requested"],
        "accepted_count": len(jobs_out),
        "rejected_count": len(sampled["rejected"]),
        "jobs": jobs_out,
        "rejected": sampled["rejected"],
        "message": assist_criticality.summary_message(len(jobs_out), sampled["requested"]),
    }
    if selection is not None:
        out["selection"] = selection
    return out


def _picked_batch(logical: dict, parameters: list[dict], body: ScenarioVariantBatchInput):
    """R52: kiểm lại các bộ đã tick (điều kiện cứng trong miền nới R51); bộ không đạt vào `rejected`."""
    if body.constraints or body.relax or "count" in body.model_fields_set:
        raise ValueError("Gửi danh sách kịch bản đã chọn thì không kèm count, constraints hay relax.")
    if not 1 <= len(body.items) <= assist_criticality.PICKED_MAX:
        raise ValueError(f"Chọn từ 1 tới {assist_criticality.PICKED_MAX} kịch bản để sinh.")
    accepted, rejected = assist_criticality.check_picked(logical, parameters, [i.values for i in body.items])
    rows = [{"values": item["values"],
             "selection": {"mode": "picked", "model_version": assist_derived.MODEL_VERSION,
                           **{k: item[k] for k in ("predicted_level", "predicted_min_ttc", "widened")}}}
            for item in accepted]
    return {"requested": len(body.items), "accepted": rows, "rejected": rejected}, {"mode": "picked"}


@app.post("/api/v1/scenarios/{scenario_id}/variants/suggest")
def suggest_scenario_variants(scenario_id: str, body: ScenarioVariantSuggestInput, db: Session = Depends(get_db),
                              _=Depends(require_role("engineer"))):
    """R52: gợi ý bộ giá trị (R51, hoặc R46 cách A khi có ràng buộc). Không tạo job, không ghi DB."""
    source = db.get(Scenario, scenario_id)
    if source is None:
        raise HTTPException(404, detail={"code": "SCENARIO_NOT_FOUND", "message": "Không tìm thấy kịch bản nguồn."})
    if source.status != "draft":
        raise HTTPException(409, detail={"code": "VARIANT_SOURCE_NOT_DRAFT", "message": "Chỉ tạo biến thể từ kịch bản Bản nháp."})
    if source.event.run.is_mock:
        raise HTTPException(409, detail={"code": "MOCK_VARIANT_UNSUPPORTED", "message": "Run demo không có dữ liệu logic để sinh biến thể. Hãy dùng Run pipeline thật."})
    _require_batch_type(source)
    original_xosc = _stored_xosc(source)
    logical_path = original_xosc.with_name("logical.json") if original_xosc else None
    if logical_path is None or not logical_path.is_file():
        raise HTTPException(409, detail={"code": "VARIANT_SOURCE_MISSING", "message": "Kịch bản nguồn thiếu dữ liệu logic để tạo biến thể."})
    try:
        logical = json.loads(logical_path.read_text(encoding="utf-8"))
        if body.constraints:
            if not 1 <= body.count <= assist_derived.BATCH_SIZE:
                raise ValueError(f"Gợi ý theo ràng buộc tối đa {assist_derived.BATCH_SIZE} kịch bản.")
            batch = ScenarioVariantBatchInput(count=body.count, constraints=body.constraints, relax=body.relax)
            sampled, selection = _select_constrained_batch(logical, source.parameters or [], batch)
            target = selection.get("target")
            suggestions = []
            for item in sampled["accepted"]:
                result = assist_derived.evaluate(logical, item["values"])
                suggestions.append({"values": {k: round(float(v), 6) for k, v in item["values"].items()},
                                    "predicted_level": result.get("predicted_conflict"),
                                    "predicted_min_ttc": result.get("min_ttc"), "widened": False,
                                    "target_value": result.get(target) if target else None})
            mode = "constrained"
        else:
            sampled, selection = _select_criticality_batch(db, source, logical, body.count)
            suggestions = [{"values": item["values"], **{k: item["selection"][k] for k in (
                "predicted_level", "predicted_min_ttc", "widened")}} for item in sampled["accepted"]]
            mode = "criticality"
    except (OSError, ValueError) as exc:
        raise HTTPException(422, detail={"code": "VARIANT_BATCH_INVALID", "message": str(exc)}) from exc
    return {"mode": mode, "requested": body.count, "suggestions": suggestions, "selection": selection,
            "message": f"Gợi ý {len(suggestions)}/{body.count} kịch bản."}


def _select_criticality_batch(db: Session, source: Scenario, logical: dict, count: int):
    """R51: chọn theo mức nguy hiểm, khử trùng với các biến thể đã có/đang sinh của cùng nguồn."""
    import secrets

    existing = db.scalars(select(ScenarioVariantJob.values).where(
        ScenarioVariantJob.source_scenario_id == source.id, ScenarioVariantJob.status != "failed")).all()
    picked = assist_criticality.select_by_criticality(
        logical, source.parameters or [], count, existing=[v for v in existing if v], seed=secrets.randbits(32))
    accepted = [{"values": item["values"],
                 "selection": {"mode": "criticality", "model_version": picked["model_version"],
                               "selection_version": picked["selection_version"],
                               "predicted_level": item["predicted_level"],
                               "predicted_min_ttc": item["predicted_min_ttc"], "widened": item["widened"]}}
                for item in picked["selected"]]
    selection = {k: v for k, v in picked.items() if k not in ("selected", "requested")}
    return {"requested": count, "accepted": accepted, "rejected": []}, selection


def _select_constrained_batch(logical: dict, parameters: list[dict], body: ScenarioVariantBatchInput):
    """Cách A (R46): rải ứng viên trong Min/Max, lọc bằng mô hình nhanh, chọn đều. Lỗi nâng ValueError."""
    import secrets

    ranges = assist_derived.ranges_from_parameters(parameters, logical)
    if not ranges:
        raise ValueError("Kịch bản này không có tham số đầu vào để lấy mẫu biến thể.")
    constraints = [dict(c) for c in body.constraints or []]
    relax = list(body.relax or [])
    allowed = tuple(ranges) + assist_derived.derived_keys(logical["event_type"])
    errors = (assist_derived.validate_constraints(constraints, allowed)
              + assist_derived.validate_relax(relax, logical["event_type"]))
    if errors:
        raise ValueError(" ".join(errors))
    picked = assist_derived.select_batch(logical, ranges, constraints, size=body.count,
                                         seed=secrets.randbits(32), relax=relax)
    selection = {k: picked[k] for k in ("target", "sampled", "feasible_count", "enough", "rejected_by_reason")}
    return ({"requested": body.count, "accepted": [{"values": v} for v in picked["selected"]], "rejected": []},
            selection)


def _assist_dict(row: ParameterAssist) -> dict:
    return {
        "id": row.id, "scenario_id": row.scenario_id, "kind": row.kind, "status": row.status,
        "error_code": row.error_code, "provider": row.provider, "model": row.model,
        "prompt_version": row.prompt_version, "prompt_text": row.prompt_text, "proposal": row.proposal,
        "validation": row.validation, "tool_calls": row.tool_calls, "input_tokens": row.input_tokens,
        "output_tokens": row.output_tokens, "latency_ms": row.latency_ms, "requested_by": row.requested_by,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@app.post("/api/v1/scenarios/{scenario_id}/parameter-assist")
def create_parameter_assist(scenario_id: str, body: ParameterAssistInput, db: Session = Depends(get_db),
                            user=Depends(require_role("engineer"))):
    """R47: câu mục tiêu → ràng buộc. Gọi LLM đồng bộ (tối đa 45 s); kết quả chỉ là đề xuất."""
    source = db.get(Scenario, scenario_id)
    if source is None:
        raise HTTPException(404, detail={"code": "SCENARIO_NOT_FOUND", "message": "Không tìm thấy kịch bản nguồn."})
    if source.status != "draft":
        raise HTTPException(409, detail={"code": "VARIANT_SOURCE_NOT_DRAFT", "message": "Chỉ gợi ý tham số cho kịch bản Bản nháp."})
    if source.event.run.is_mock:
        raise HTTPException(409, detail={"code": "MOCK_VARIANT_UNSUPPORTED", "message": "Run demo không có dữ liệu logic. Hãy dùng Run pipeline thật."})
    _require_batch_type(source, "assist")
    original_xosc = _stored_xosc(source)
    logical_path = original_xosc.with_name("logical.json") if original_xosc else None
    if logical_path is None or not logical_path.is_file():
        raise HTTPException(409, detail={"code": "VARIANT_SOURCE_MISSING", "message": "Kịch bản nguồn thiếu dữ liệu logic."})
    try:
        logical = json.loads(logical_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(409, detail={"code": "VARIANT_SOURCE_MISSING", "message": "Không đọc được dữ liệu logic."}) from exc
    try:
        record = assist_llm.propose(logical, source.parameters or [], body.prompt)
    except NotEligibleError as exc:
        raise HTTPException(409, detail={"code": "PARAMETER_ASSIST_NOT_ELIGIBLE", "message": str(exc)}) from exc
    except ValueError as exc:
        raise HTTPException(422, detail={"code": "PARAMETER_ASSIST_INVALID", "message": str(exc)}) from exc
    row = ParameterAssist(scenario_id=source.id, requested_by=user["id"],
                          **{k: record.get(k) for k in (
                              "kind", "prompt_text", "status", "error_code", "provider", "model", "prompt_version",
                              "request_context", "raw_output", "proposal", "validation", "input_tokens",
                              "output_tokens", "latency_ms")},
                          tool_calls=record.get("tool_calls") or [])
    db.add(row)
    db.commit()
    return _assist_dict(row)


@app.get("/api/v1/scenarios/{scenario_id}/parameter-assist")
def list_parameter_assist(scenario_id: str, db: Session = Depends(get_db), _=Depends(current_user)):
    if db.get(Scenario, scenario_id) is None:
        raise HTTPException(404, detail={"code": "SCENARIO_NOT_FOUND", "message": "Không tìm thấy kịch bản."})
    rows = (db.query(ParameterAssist).filter(ParameterAssist.scenario_id == scenario_id)
            .order_by(ParameterAssist.created_at.desc()).limit(20).all())
    return [_assist_dict(r) for r in rows]


@app.get("/api/v1/scenario-variants/{job_id}")
def get_scenario_variant_job(job_id: str, db: Session = Depends(get_db), _=Depends(current_user)):
    job = db.get(ScenarioVariantJob, job_id)
    if job is None:
        raise HTTPException(404, detail={"code": "VARIANT_JOB_NOT_FOUND", "message": "Không tìm thấy yêu cầu sinh kịch bản."})
    variant = db.get(Scenario, job.scenario_id) if job.scenario_id else None
    return {"id": job.id, "status": job.status, "error": job.error,
            "batch_id": job.batch_id, "selection": job.selection,
            "scenario": scenario_dict(variant) if variant else None}

def _real_scenario_or_404(db: Session, scenario_id: str) -> Scenario:
    s = db.get(Scenario, scenario_id)
    if not s:
        raise HTTPException(404, detail="Scenario not found")
    if s.event.run.is_mock:
        raise HTTPException(404, detail={"code": "MOCK_RUN", "message": "Run mock không có mô phỏng esmini."})
    return s


def _stored_xosc(s: Scenario) -> Path | None:
    """Đường dẫn `.xosc` của scenario nếu tồn tại và nằm trong storage (R27: không đọc ngoài root)."""
    if not s.xosc_key:
        return None
    path = (STORAGE_ROOT / s.xosc_key).resolve()
    return path if path.is_relative_to(STORAGE_ROOT.resolve()) and path.is_file() else None


@app.get("/api/v1/scenarios/{scenario_id}/trajectory")
def get_trajectory(scenario_id: str, db: Session = Depends(get_db), _=Depends(current_user)):
    s = _real_scenario_or_404(db, scenario_id)
    xosc = _stored_xosc(s)
    traj_path = xosc.with_name(TRAJECTORY_FILE) if xosc else None
    if traj_path is None or not traj_path.is_file():
        raise HTTPException(404, detail={"code": "NO_TRAJECTORY",
                                         "message": "Chưa có mô phỏng. Bấm Chạy thử trong esmini để xem."})
    return trajectory_payload(s, xosc, traj_path, s.sim_status)


@app.get("/api/v1/scenarios/{scenario_id}/road")
def get_road(scenario_id: str, db: Session = Depends(get_db), _=Depends(current_user)):
    """Làn của `.xodr` cạnh `.xosc`, lấy mẫu thành đa giác cho phát lại 2D (R56)."""
    s = _real_scenario_or_404(db, scenario_id)
    xosc = _stored_xosc(s)
    xodr = xosc.with_name(ROAD_FILE_NAME) if xosc else None
    try:
        lanes = road_lanes(xodr) if xodr is not None and xodr.is_file() else []
    except (OSError, ValueError, ET.ParseError):
        lanes = []
    if not lanes:
        raise HTTPException(404, detail={"code": "NO_ROAD", "message": "Không đọc được bản đồ OpenDRIVE của kịch bản."})
    return {"lanes": lanes}


@app.get("/api/v1/scenarios/{scenario_id}/log")
def get_log_tracks(scenario_id: str, db: Session = Depends(get_db), _=Depends(current_user)):
    """Log gốc quanh sự kiện của kịch bản gốc c2 (R56, `log_tracks.json`)."""
    s = _real_scenario_or_404(db, scenario_id)
    xosc = _stored_xosc(s)
    path = xosc.with_name(LOG_TRACKS_FILE) if xosc else None
    if path is None or not path.is_file():
        raise HTTPException(404, detail={"code": "NO_LOG",
                                         "message": "Kịch bản này không lưu log gốc (Run cũ, biến thể hoặc đường thẳng)."})
    return json.loads(path.read_text(encoding="utf-8"))


def trajectory_payload(s: Scenario, xosc: Path | None, trajectory: Path, status: str) -> dict:
    log = None
    road_geometry = None
    try:
        if xosc is not None:
            logical = json.loads(xosc.with_name("logical.json").read_text(encoding="utf-8"))
            log = {"t": logical["log_t"], "rel": logical["log_rel"]}
            road_geometry = logical.get("road_geometry")
    except (OSError, ValueError, KeyError):
        log = None
    return {"scenario_id": s.id, "event_type": s.event.event_type, "sim_status": status,
            "ego_is_proxy": s.event.ego_is_proxy, "ego_track_id": s.event.ego_track_id, "curved": "duong_cong" in (s.tags or []),
            "road_geometry": road_geometry,
            "road": {"lane_width": GENERATOR_CFG["LANE_W"], "lanes_per_side": 2, "length": GENERATOR_CFG["ROAD_LEN"]},
            "trajectory": json.loads(trajectory.read_text(encoding="utf-8")), "log": log}


def _set_physics(s: Scenario, physics: dict | None, conflict_level: str | None = None,
                 min_ttc: float | None = None) -> None:
    """Ghi kết quả kiểm tra vật lý (R14a) và mức xung đột esmini (R51); None = chưa có quỹ đạo mới."""
    s.physics_checks = physics
    s.physics_status = physics["status"] if physics else "unknown"
    s.conflict_level, s.min_ttc = conflict_level, min_ttc


@app.patch("/api/v1/scenarios/{scenario_id}")
def patch_scenario(scenario_id: str, body: ScenarioUpdate, db: Session = Depends(get_db), user=Depends(require_role("engineer"))):
    s = db.get(Scenario, scenario_id)
    if not s or s.status not in {"draft", "changes_requested"}:
        raise HTTPException(409, detail={"code": "INVALID_STATE", "message": "Scenario không ở trạng thái có thể sửa."})
    changed = False
    if body.tags is not None:
        s.tags = body.tags
    if body.parameters is not None:
        # JSON columns do not reliably track nested dict mutation. Build a fresh
        # value all the way down so edited ranges are persisted on every DB backend.
        current = [dict(parameter) for parameter in (s.parameters or [])]
        by_key = {parameter["key"]: index for index, parameter in enumerate(current)}
        for item in body.parameters:
            key = item.get("key")
            if key not in by_key or set(item) - {"key", "range_min", "range_max"}:
                raise HTTPException(400, detail="Only parameter ranges can be edited")
            index = by_key[key]
            current[index] = {
                **current[index],
                **{field: item[field] for field in ("range_min", "range_max") if field in item},
                "range_source": "edited",
            }
            changed = True
        from .pipeline_core.validators import validate_ranges

        try:
            validate_ranges(current, event_type=s.event.event_type)
        except ValueError as exc:
            raise HTTPException(422, detail={"code": "INVALID_DOMAIN", "layer": "logical",
                                             "message": str(exc)}) from exc
        s.parameters = current
    if changed:
        s.sim_dirty = True
        s.sim_status = "unknown"
        _set_physics(s, None)
    if s.status == "changes_requested":
        s.status = "draft"
    db.commit()
    return scenario_dict(s)


@app.post("/api/v1/scenarios/{scenario_id}/validate", status_code=202)
def validate_scenario(scenario_id: str, db: Session = Depends(get_db), user=Depends(require_role("engineer"))):
    s = db.get(Scenario, scenario_id, with_for_update=True)
    if not s:
        raise HTTPException(404, detail="Scenario not found")
    if s.event.run.is_mock:
        # Run mock: kết quả mock, được đánh dấu is_mock trên API/UI.
        s.xml_status, s.sim_status, s.sim_dirty = "valid", "passed", False
        s.rmse_longitudinal, s.rmse_lateral = 0.18, 0.12
        db.commit()
        return scenario_dict(s)
    xosc = (STORAGE_ROOT / s.xosc_key).resolve() if s.xosc_key else None
    if xosc is None or not xosc.is_relative_to(STORAGE_ROOT.resolve()) or not xosc.is_file():
        s.sim_status = "unknown"
        s.failure_reason = s.failure_reason or "Không có file .xosc để chạy thử."
        _set_physics(s, None)
        db.commit()
        return scenario_dict(s)
    logical_path = xosc.with_name("logical.json")
    try:
        logical = json.loads(logical_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        s.sim_status = "unknown"
        s.failure_reason = "Không có dữ liệu kịch bản để chạy thử."
        _set_physics(s, None)
        db.commit()
        return scenario_dict(s)
    try:
        out = revalidate(xosc, logical, ESMINI_BIN)
    except Exception as exc:   # lỗi ngoài dự kiến: báo lý do thay vì trả 500
        s.sim_status = "unknown"
        s.failure_reason = f"Không chạy thử được: {type(exc).__name__}"
        _set_physics(s, None)
        db.commit()
        return scenario_dict(s)
    if out.log:
        xosc.with_name("simulation.log").write_text(out.log, encoding="utf-8")
    traj_path = xosc.with_name(TRAJECTORY_FILE)
    if out.trajectory is not None:
        traj_path.write_text(json.dumps(out.trajectory, allow_nan=False), encoding="utf-8")
    else:   # lần chạy không cho ra bảng mô phỏng: bỏ quỹ đạo cũ để web không hiện kết quả lỗi thời
        traj_path.unlink(missing_ok=True)
    s.xml_status, s.sim_status = out.xml_status, out.sim_status
    s.rmse_longitudinal, s.rmse_lateral = out.rmse_longitudinal, out.rmse_lateral
    s.failure_reason = out.failure_reason
    _set_physics(s, out.physics, out.conflict_level, out.min_ttc)
    s.sim_dirty = False
    db.commit()
    return scenario_dict(s)


@app.post("/api/v1/scenarios/{scenario_id}/submit")
def submit_scenario(scenario_id: str, db: Session = Depends(get_db), user=Depends(require_role("engineer"))):
    s = db.get(Scenario, scenario_id)
    if not s:
        raise HTTPException(404, detail="Scenario not found")
    # R13/R63: gửi lại được từ "Yêu cầu sửa"; mỗi điều kiện có mã lỗi riêng.
    if s.status not in {"draft", "changes_requested"}:
        raise HTTPException(409, detail={"code": "INVALID_STATE", "message": "Kịch bản đang chờ duyệt hoặc đã có quyết định."})
    if s.xml_status != "valid":
        raise HTTPException(409, detail={"code": "XML_INVALID", "message": "File kịch bản XML chưa hợp lệ."})
    if s.sim_dirty:
        raise HTTPException(409, detail={"code": "SIM_STALE", "message": "Khoảng vừa đổi, hãy chạy thử esmini lại trước khi gửi."})
    if s.sim_status != "passed":
        raise HTTPException(409, detail={"code": "SIM_NOT_PASSED", "message": "Kịch bản cần chạy thử esmini đạt trước khi gửi duyệt."})
    s.status, s.submitted_by, s.submitted_at = "submitted", user["id"], datetime.now(UTC)
    db.commit()
    return scenario_dict(s)


@app.get("/api/v1/reviews")
def reviews(status: str = "submitted", db: Session = Depends(get_db), user=Depends(current_user)):
    rows = db.scalars(select(Scenario).where(Scenario.status == status)
                      .options(selectinload(Scenario.event).selectinload(Event.run))).all()
    policy = load_variant_bounds()
    return [{**scenario_dict(s, policy=policy), "can_decide": user["role"] in {"reviewer", "admin"}} for s in rows]


def review_simulation_dict(job: ReviewSimulation) -> dict:
    map_name = None
    manifest = job_directory(job) / "manifest.json"
    try:
        map_name = json.loads(manifest.read_text(encoding="utf-8")).get("map")
    except (OSError, ValueError, AttributeError):
        pass
    return {"id": job.id, "scenario_id": job.scenario_id, "simulator": job.simulator,
            "status": job.status, "error": job.error, "available_views": _review_camera_views(job),
            "map_name": map_name,
            "physics_result": job.physics_result, "origin": job.origin,
            "priority": job.priority, "media_status": job.media_status}


@app.get("/api/v1/runs/{run_id}/carla-progress")
def carla_progress(run_id: str, db: Session = Depends(get_db), _=Depends(current_user)):
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(404, detail="Không tìm thấy Run.")
    scenarios = db.scalars(select(Scenario).where(Scenario.run_id == run_id)).all()
    from .carla_dispatch import fingerprint

    eligible = [s for s in scenarios if not run.is_mock and s.xml_status == "valid"
                and s.sim_status == "passed" and not s.sim_dirty and fingerprint(s)]
    counts = dict(eligible=len(eligible), skipped=len(scenarios) - len(eligible),
                  queued=0, running=0, completed=0, media_ready=0, not_requested=0, validation={},
                  skipped_reasons=[{"scenario_id": s.id, "reason": s.failure_reason or
                                    ("Run mock" if run.is_mock else "Chưa đủ XML/esmini/artifact hợp lệ.")}
                                   for s in scenarios if s not in eligible])
    for scenario in eligible:
        job = db.scalar(select(ReviewSimulation).where(
            ReviewSimulation.scenario_id == scenario.id,
            ReviewSimulation.source_fingerprint == fingerprint(scenario),
        ).order_by(ReviewSimulation.created_at.desc()).limit(1))
        if job is None:
            counts["not_requested" if run.town05_validation_mode in {"preflight", "disabled"} else "queued"] += 1
            continue
        key = job.status if job.status in ("queued", "running") else "completed"
        counts[key] += 1
        counts["media_ready"] += int(job.media_status == "ready")
        state = (job.physics_result or {}).get("status", "not_run")
        counts["validation"][state] = counts["validation"].get(state, 0) + 1
    phase = ("town05_admission" if run.town05_status in {"checking", "preflight_checking"}
             else "review_on_demand" if run.town05_validation_mode == "preflight" and run.status == "succeeded"
             else "preflight_failed" if run.town05_validation_mode == "preflight" and run.status == "failed"
             else "failed" if run.status == "failed"
             else "carla" if run.status == "succeeded" else "esmini")
    return {"phase": phase, **counts}


@app.post("/api/v1/scenarios/{scenario_id}/review-simulations/{job_id}/rescore")
def rescore_review(scenario_id: str, job_id: str, db: Session = Depends(get_db), _=Depends(current_user)):
    job = db.get(ReviewSimulation, job_id, with_for_update=True)
    if job is None or job.scenario_id != scenario_id:
        raise HTTPException(404, detail="Không tìm thấy job.")
    if job.simulator not in ("carla", "carla_opendrive") or job.status in ACTIVE_STATUSES:
        raise HTTPException(409, detail="Job chưa hoàn tất CARLA.")
    directory = job_directory(job)
    source = directory / "inputs" / "scenario.xosc"
    if not source.is_file():
        raise HTTPException(409, detail="Job cũ thiếu snapshot, cần chạy lại CARLA.")
    from .pipeline_core.review_physics import evaluate

    job.physics_history = [*(job.physics_history or []),
                           {"at": datetime.now(UTC).isoformat(), "result": job.physics_result}]
    job.physics_result = evaluate(directory, source)
    db.commit()
    return review_simulation_dict(job)


def _review_camera_views(job: ReviewSimulation) -> list[str]:
    if job.simulator not in ("carla", "carla_opendrive") or job.status != "succeeded":
        return []
    root = STORAGE_ROOT.resolve()
    directory = job_directory(job).resolve()
    if not directory.is_relative_to(root):
        return []
    if (directory / "manifest.json").is_file():
        complete = all(
            (directory / filename).resolve().is_relative_to(root) and (directory / filename).is_file()
            for filename in CAMERA_FILES.values()
        )
        return list(CAMERA_FILES) if complete else []
    # Older CARLA jobs contain a single `video.mp4` without a manifest.
    legacy_video = directory / CAMERA_FILES["chase"]
    return ["chase"] if legacy_video.resolve().is_relative_to(root) and legacy_video.is_file() else []


@app.post("/api/v1/scenarios/{scenario_id}/review-simulations", status_code=202)
def start_review_simulation(
    scenario_id: str, body: ReviewSimulationInput, db: Session = Depends(get_db),
    user=Depends(current_user),
):
    s = db.scalar(select(Scenario).where(Scenario.id == scenario_id).with_for_update())
    if s is None or s.status != "submitted":
        raise HTTPException(409, detail={"code": "INVALID_STATE", "message": "Kịch bản không còn chờ duyệt."})
    if s.event.run.is_mock:
        raise HTTPException(409, detail={"code": "MOCK_RUN", "message": "Chỉ chạy mô phỏng cho kịch bản từ Run thật."})
    if _stored_xosc(s) is None:
        raise HTTPException(404, detail=_ARTIFACT_NOT_FOUND)
    if body.simulator in ("carla", "carla_opendrive") and s.event.event_type in CARLA_UNSUPPORTED_TYPES:
        raise HTTPException(409, detail={"code": "CARLA_TYPE_UNSUPPORTED",
                                         "message": "Chưa có bản CARLA cho loại tình huống này."})
    if body.simulator in ("carla", "carla_opendrive") and not CARLA_REVIEW_ENABLED:
        raise HTTPException(503, detail={"code": "CARLA_UNAVAILABLE",
                                         "message": "Chưa bật runner CARLA cho hàng duyệt."})
    if body.simulator in ("carla", "carla_opendrive"):
        from .carla_dispatch import request_job

        job = request_job(db, s, user["id"], interactive=True, simulator=body.simulator)
        if job is None:
            raise HTTPException(409, detail="Thiếu artifact để đối chiếu CARLA.")
        db.commit()
        return review_simulation_dict(job)
    active = db.scalars(select(ReviewSimulation).where(
        ReviewSimulation.scenario_id == s.id, ReviewSimulation.status.in_(ACTIVE_STATUSES),
    ).with_for_update()).all()
    now = datetime.now(UTC)
    for existing in active:
        if not expire_job(existing, now):
            raise HTTPException(409, detail={"code": "REVIEW_SIM_BUSY",
                                             "message": "Kịch bản đang có một lần mô phỏng."})
    job = ReviewSimulation(scenario_id=s.id, requested_by=user["id"], simulator=body.simulator)
    db.add(job)
    db.commit()
    try:
        queue = "carla-review" if body.simulator == "carla" else "celery"
        process_review_simulation.apply_async(args=[job.id], queue=queue, expires=300)
    except Exception:
        job.status, job.error = "failed", "Không thể đưa lần mô phỏng vào hàng đợi."
        job.finished_at = datetime.now(UTC)
        db.commit()
        raise HTTPException(503, detail={"code": "QUEUE_UNAVAILABLE", "message": job.error})
    return review_simulation_dict(job)


@app.get("/api/v1/scenarios/{scenario_id}/review-simulations/latest")
def latest_review_simulation(
    scenario_id: str,
    simulator: Literal["esmini", "carla", "carla_opendrive"] | None = Query(default=None),
    db: Session = Depends(get_db),
    _=Depends(current_user),
):
    stmt = select(ReviewSimulation).where(ReviewSimulation.scenario_id == scenario_id)
    if simulator is not None:
        stmt = stmt.where(ReviewSimulation.simulator == simulator)
    job = db.scalar(stmt.order_by(ReviewSimulation.created_at.desc()).limit(1).with_for_update())
    if job is None:
        return None
    if expire_job(job, datetime.now(UTC)):
        db.commit()
    return review_simulation_dict(job)


@app.get("/api/v1/scenarios/{scenario_id}/review-simulations/{job_id}")
def get_review_simulation(
    scenario_id: str, job_id: str, db: Session = Depends(get_db), _=Depends(current_user),
):
    job = db.scalar(select(ReviewSimulation).where(
        ReviewSimulation.id == job_id, ReviewSimulation.scenario_id == scenario_id,
    ).with_for_update())
    if job is None:
        raise HTTPException(404, detail="Không tìm thấy lần mô phỏng.")
    if expire_job(job, datetime.now(UTC)):
        db.commit()
    return review_simulation_dict(job)


@app.get("/api/v1/scenarios/{scenario_id}/review-simulations/{job_id}/{media}")
def review_simulation_media(
    scenario_id: str, job_id: str, media: Literal["trajectory", "video"],
    view: Literal["chase", "driver", "top"] = Query(default="chase"),
    db: Session = Depends(get_db), _=Depends(current_user),
):
    job = db.get(ReviewSimulation, job_id)
    allowed = ("carla", "carla_opendrive") if media == "video" else ("esmini",)
    if job is None or job.scenario_id != scenario_id or job.status != "succeeded" or job.simulator not in allowed:
        raise HTTPException(404, detail=_ARTIFACT_NOT_FOUND)
    if media == "video" and view not in _review_camera_views(job):
        raise HTTPException(404, detail={"code": "CAMERA_VIEW_NOT_FOUND",
                                         "message": "Góc xem này chưa có trong lần mô phỏng."})
    filename = CAMERA_FILES[view] if media == "video" else TRAJECTORY_FILE
    path = (job_directory(job) / filename).resolve()
    if not path.is_relative_to(STORAGE_ROOT.resolve()) or not path.is_file():
        if media == "video":
            raise HTTPException(404, detail={"code": "CAMERA_VIEW_NOT_FOUND",
                                             "message": "Góc xem này chưa có trong lần mô phỏng."})
        raise HTTPException(404, detail=_ARTIFACT_NOT_FOUND)
    if media == "video":
        return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "private, max-age=3600, immutable"})
    scenario = db.get(Scenario, scenario_id)
    return trajectory_payload(scenario, _stored_xosc(scenario), path, "passed")


@app.post("/api/v1/scenarios/{scenario_id}/review")
def review_scenario(scenario_id: str, body: ReviewInput, db: Session = Depends(get_db), user=Depends(require_role("reviewer"))):
    s = db.get(Scenario, scenario_id)
    if not s or s.status != "submitted":
        raise HTTPException(409, detail={"code": "INVALID_STATE", "message": "Scenario không còn chờ duyệt."})
    if body.decision != "approve" and not (body.comment or "").strip():
        raise HTTPException(409, detail={"code": "COMMENT_REQUIRED", "message": "Hãy nhập lý do trước khi gửi quyết định."})
    s.status = {"approve": "approved", "reject": "rejected", "request_changes": "changes_requested"}[body.decision]
    s.decided_by, s.decided_at = user["id"], datetime.now(UTC)
    db.add(Review(scenario_id=s.id, decision=body.decision, comment=body.comment, actor=user["id"]))
    db.commit()
    return scenario_dict(s)


@app.get("/api/v1/library")
def library(event_type: list[str] | None = Query(default=None), tag: str | None = None,
            q: str | None = None, status: list[str] | None = Query(default=None),
            db: Session = Depends(get_db), _=Depends(current_user)):
    statuses = status or ["draft", "submitted", "approved"]
    rows = db.scalars(select(Scenario).where(Scenario.status.in_(statuses))
                      .options(selectinload(Scenario.event).selectinload(Event.run))).all()
    policy = load_variant_bounds()
    result = [scenario_dict(s, policy=policy) for s in rows]
    if event_type:
        result = [s for s in result if s["event_type"] in event_type]
    if tag:
        result = [s for s in result if any(tag.lower() in t.lower() for t in s["tags"])]
    if q:
        result = [s for s in result if q.lower() in s["code"].lower() or q.lower() in s["event_type"].lower()]
    return result


_ARTIFACT_NOT_FOUND = {"code": "ARTIFACT_NOT_FOUND", "message": "Tệp kịch bản hiện không khả dụng."}
_ZIP_STATUS = {"draft": "ban-nhap", "changes_requested": "ban-nhap", "submitted": "cho-duyet",
               "approved": "da-duyet", "rejected": "tu-choi"}
_MAX_SOURCE_LOG_ENTRIES = 10_000


def _zip_source_directory(z, scene, base):
    """On POSIX, anchor every open to a directory fd and never follow links."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root_fd = os.open(base, flags)
    current_fd = root_fd
    try:
        for part in scene.relative_to(base).parts:
            next_fd = os.open(part, flags, dir_fd=current_fd)
            if current_fd != root_fd:
                os.close(current_fd)
            current_fd = next_fd
        count = 0

        def walk(directory_fd, archive_path):
            nonlocal count
            z.writestr(f"{archive_path}/", b"")
            with os.scandir(directory_fd) as entries:
                for entry in entries:
                    if "\\" in entry.name:
                        raise ValueError("invalid source entry")
                    count += 1
                    if count > _MAX_SOURCE_LOG_ENTRIES:
                        raise HTTPException(413, detail={"code": "SOURCE_LOG_TOO_LARGE",
                            "message": "Thư mục log có quá nhiều mục để đóng gói."})
                    info = entry.stat(follow_symlinks=False)
                    name = f"{archive_path}/{entry.name}"
                    if stat.S_ISDIR(info.st_mode):
                        child = os.open(entry.name, flags, dir_fd=directory_fd)
                        try:
                            walk(child, name)
                        finally:
                            os.close(child)
                    elif stat.S_ISREG(info.st_mode):
                        fd = os.open(entry.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                                     dir_fd=directory_fd)
                        with os.fdopen(fd, "rb") as source:
                            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                                raise ValueError("not a regular file")
                            with z.open(name, "w", force_zip64=True) as dest:
                                shutil.copyfileobj(source, dest, length=1024 * 1024)
                    else:
                        raise ValueError("link or non-regular file")

        walk(current_fd, scene.name)
    finally:
        if current_fd != root_fd:
            os.close(current_fd)
        os.close(root_fd)


def _add_source_log(z: zipfile.ZipFile, s: Scenario) -> None:
    """Include the scene identified by the original event, without following links."""
    error = {"code": "SOURCE_LOG_UNAVAILABLE", "message": "Không thể đọc thư mục log nguồn của kịch bản."}
    try:
        event = s.event
        run = event.run
        scene_id = event.scene_id
        if (run.dataset not in AV2_SPLITS or not scene_id or scene_id in {".", ".."}
                or "/" in scene_id or "\\" in scene_id):
            raise ValueError("invalid source")
        base = AV2_DATA_ROOT.resolve()
        root = (base / (run.dataset_path_ref or AV2_SPLITS[run.dataset])).resolve()
        if not root.is_relative_to(base):
            raise ValueError("invalid dataset root")
        scene = root if root.name == scene_id else root / scene_id
        if (scene.is_symlink() or getattr(scene, "is_junction", lambda: False)()
                or not scene.is_dir() or scene.resolve() != scene):
            raise ValueError("invalid scene")
        trusted_scene = scene

        if os.name == "posix":
            _zip_source_directory(z, scene, base)
            return

        def fail_walk(exc):
            raise exc

        count = 0
        for directory, dirs, files in os.walk(scene, onerror=fail_walk, followlinks=False):
            directory = Path(directory)
            count += len(dirs) + len(files)
            if count > _MAX_SOURCE_LOG_ENTRIES:
                raise HTTPException(413, detail={"code": "SOURCE_LOG_TOO_LARGE",
                    "message": "Thư mục log có quá nhiều mục để đóng gói."})
            if any("\\" in name or (directory / name).is_symlink() or
                   getattr(directory / name, "is_junction", lambda: False)()
                   for name in dirs + files):
                raise ValueError("symbolic link in source")
            relative = directory.relative_to(scene.parent).as_posix()
            z.writestr(f"{relative}/", b"")
            for name in sorted(files):
                path = directory / name
                if not path.is_file():
                    raise ValueError("invalid source file")
                # Windows cannot use POSIX dir_fd/O_NOFOLLOW. Verify the path of
                # the opened handle before reading, so a swapped link cannot leak
                # a file outside the selected scene.
                import ctypes
                import msvcrt

                with path.open("rb") as source:
                    handle = msvcrt.get_osfhandle(source.fileno())
                    api = ctypes.windll.kernel32.GetFinalPathNameByHandleW
                    api.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32]
                    api.restype = ctypes.c_uint32
                    size = api(handle, None, 0, 0)
                    if not size:
                        raise OSError("cannot resolve source handle")
                    final = ctypes.create_unicode_buffer(size + 1)
                    if not api(handle, final, len(final), 0):
                        raise OSError("cannot resolve source handle")
                    name_on_disk = final.value.removeprefix("\\\\?\\")
                    if name_on_disk.startswith("UNC\\"):
                        name_on_disk = "\\\\" + name_on_disk[4:]
                    if not Path(name_on_disk).is_relative_to(trusted_scene):
                        raise ValueError("source handle outside scene")
                    if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                        raise ValueError("not a regular file")
                    with z.open(f"{relative}/{name}", "w", force_zip64=True) as dest:
                        shutil.copyfileobj(source, dest, length=1024 * 1024)
            dirs.sort()
    except (AttributeError, OSError, ValueError) as exc:
        raise HTTPException(404, detail=error) from exc


def scenario_zip(s: Scenario):
    """Package the original esmini scenario and a standalone CARLA conversion."""
    xosc = _stored_xosc(s)
    if xosc is None or not s.xodr_key:
        raise HTTPException(404, detail=_ARTIFACT_NOT_FOUND)
    xodr = (STORAGE_ROOT / s.xodr_key).resolve()
    if not xodr.is_relative_to(STORAGE_ROOT.resolve()) or not xodr.is_file():
        raise HTTPException(404, detail=_ARTIFACT_NOT_FOUND)
    original = xosc.read_bytes()
    road = xodr.read_bytes()
    if s.event.event_type in CARLA_UNSUPPORTED_TYPES:
        return _zip_buffer(s, original, road, None, None), _zip_name(s)
    carla_src = original
    carla_road = road
    logical_path = xosc.parent / "logical.json"
    if logical_path.is_file():
        try:
            logical_data = json.loads(logical_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logical_data = None
        if isinstance(logical_data, dict) and logical_data.get("road_geometry") == "av2_c2":
            from .pipeline_core.xosc_gen import build_xosc, write_road

            with tempfile.TemporaryDirectory() as tmp:
                tmp_dir = Path(tmp)
                compat_road = write_road(tmp_dir)
                compat_xosc = tmp_dir / "scenario.xosc"
                build_xosc(logical_data, road_file=ROAD_FILE_NAME).write_xml(str(compat_xosc))
                carla_src = compat_xosc.read_bytes()
                carla_road = compat_road.read_bytes()
    try:
        carla = compile_carla_xosc(carla_src)
    except (AttributeError, KeyError, TypeError, ValueError, ET.ParseError) as exc:
        raise HTTPException(422, detail={
            "code": "CARLA_EXPORT_FAILED",
            "message": "Không chuyển được kịch bản này sang định dạng CARLA.",
        }) from exc
    return _zip_buffer(s, original, road, carla, carla_road), _zip_name(s)


CARLA_UNSUPPORTED_README = (
    "Chưa có bản CARLA cho loại tình huống này (R59).\n"
    "Kịch bản oncoming_intrusion dựng trên bản đồ AV2; bản đường thẳng Town05 chưa dựng lại được\n"
    "cảnh xe lấn sang làn ngược chiều. Dùng bản trong thư mục esmini/.\n"
)


def _zip_buffer(s: Scenario, original: bytes, road: bytes, carla: bytes | None, carla_road: bytes | None):
    buf = tempfile.TemporaryFile(mode="w+b")
    try:
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(f"esmini/{s.code}.xosc", original)
            z.writestr(f"esmini/{ROAD_FILE_NAME}", road)
            if carla is None:
                z.writestr("carla/README.txt", CARLA_UNSUPPORTED_README)
            else:
                z.writestr(f"carla/{s.code}.xosc", carla)
                z.writestr(f"carla/{ROAD_FILE_NAME}", carla_road)
                z.write(CONTROLLER_FILE, f"carla/{CONTROLLER_MODULE}")
            _add_source_log(z, s)
        buf.seek(0)
    except BaseException:
        buf.close()
        raise
    return buf


def _zip_name(s: Scenario) -> str:
    name = f"{s.code}_{_ZIP_STATUS.get(s.status, s.status)}"
    if s.sim_status != "passed":
        name += "_esmini-chua-dat"
    return f"{name}.zip"


def _zip_response(s: Scenario) -> Response:
    content, name = scenario_zip(s)

    def chunks():
        try:
            while block := content.read(1024 * 1024):
                yield block
        finally:
            content.close()

    return StreamingResponse(chunks(), media_type="application/zip", background=BackgroundTask(content.close),
                             headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/v1/scenarios/{scenario_id}/download")
def download_working_copy(scenario_id: str, db: Session = Depends(get_db), _=Depends(current_user)):
    """Bản làm việc: mọi trạng thái (Run thật). Không phải bộ kiểm thử chính thức (R20)."""
    return _zip_response(_real_scenario_or_404(db, scenario_id))


@app.get("/api/v1/library/{scenario_id}/download")
def download(scenario_id: str, file: Literal["xosc", "xodr", "zip"] = "xosc", db: Session = Depends(get_db),
             _=Depends(current_user)):
    s = db.get(Scenario, scenario_id)
    if not s or s.status != "approved" or s.sim_status != "passed":
        raise HTTPException(403, detail="Only approved, simulated scenarios may be exported")
    if file == "zip":
        return _zip_response(s)
    key = s.xosc_key if file == "xosc" else s.xodr_key
    if not key:
        raise HTTPException(404, detail={"code": "NO_ROAD_FILE", "message": "Không có file đường riêng."})
    target = (STORAGE_ROOT / key).resolve()
    if not target.is_relative_to(STORAGE_ROOT.resolve()) or not target.is_file():
        raise HTTPException(404, detail=_ARTIFACT_NOT_FOUND)
    return FileResponse(target, filename=f"{s.code}.{file}")


@app.get("/api/v1/runs/{run_id}/report")
def report(run_id: str, db: Session = Depends(get_db), _=Depends(current_user)):
    run = db.get(Run, run_id)
    if not run:
        raise HTTPException(404, detail="Run not found")
    scenarios = db.scalars(select(Scenario).where(Scenario.run_id == run_id)).all()
    # R63: số mô phỏng không phụ thuộc nhãn tay; chỉ precision/recall cần nhãn (NO_LABELS).
    ran = [s for s in scenarios if s.sim_status in {"passed", "failed"}]
    pass_rate = round(sum(s.sim_status == "passed" for s in ran) / len(ran), 4) if ran else None

    def _median(values: list[float]) -> float | None:
        values = sorted(v for v in values if v is not None)
        if not values:
            return None
        mid = len(values) // 2
        return round(values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2, 4)

    return {"run": run_dict(run), "summary": {"scene_count": run.scene_count, "event_count": run.event_count,
            "processing_seconds": run.processing_seconds, "simulation_pass_rate": pass_rate,
            "rmse_longitudinal": _median([s.rmse_longitudinal for s in scenarios]),
            "rmse_lateral": _median([s.rmse_lateral for s in scenarios])},
            "metrics": None, "reason": "NO_LABELS", "is_mock": run.is_mock,
            "distribution": {kind: sum(1 for s in scenarios if s.event.event_type == kind)
                             for kind in sorted(EVENT_TYPES)}}
