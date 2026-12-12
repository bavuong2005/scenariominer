from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now_utc():
    return datetime.now(UTC)


class AuthUser(Base):
    __tablename__ = "auth_users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20), index=True)
    password_hash: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("auth_users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    dataset: Mapped[str] = mapped_column(String(30))
    dataset_path_ref: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_scenes: Mapped[int] = mapped_column(Integer, default=50)
    event_types: Mapped[list] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    step: Mapped[str] = mapped_column(String(30), default="read")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    scene_count: Mapped[int] = mapped_column(Integer, default=0)
    event_count: Mapped[int] = mapped_column(Integer, default=0)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    queue_job_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=True)
    processing_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    # R1a: "rule" = detector luật (mặc định), "rule_ml" = luật nới lỏng + ML. Nullable để ensure_schema thêm được vào DB cũ.
    detector_baseline: Mapped[str | None] = mapped_column(String(20), nullable=True, default="rule")
    ml_rejected_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # R55: event bỏ vì không dựng/chạy được trên bản đồ AV2; lý do ở runs/<id>/geometry_rejected.json. Null: Run cũ/mock.
    geometry_rejected_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # R50: nullable for existing volumes; mock/legacy runs were not Town05-validated.
    town05_validation_mode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    town05_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    town05_candidate_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    town05_checked_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    town05_filtered_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    town05_filter_reasons: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    events: Mapped[list["Event"]] = relationship(back_populates="run", cascade="all, delete-orphan")


class Event(Base):
    __tablename__ = "events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(40), index=True)
    scene_id: Mapped[str] = mapped_column(String(100))
    start_time: Mapped[float] = mapped_column(Float, default=0.0)
    end_time: Mapped[float] = mapped_column(Float, default=1.0)
    # Detector luật không có độ tin cậy => null, không điền số giả (data_model.md).
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    parameters: Mapped[list] = mapped_column(JSON, default=list)
    track_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    ego_track_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ego_is_proxy: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    detector_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    detector_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    detector_config: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    run: Mapped[Run] = relationship(back_populates="events")
    scenario: Mapped["Scenario | None"] = relationship(back_populates="event", cascade="all, delete-orphan", uselist=False)


class Scenario(Base):
    __tablename__ = "scenarios"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), unique=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    parent_scenario_id: Mapped[str | None] = mapped_column(ForeignKey("scenarios.id", ondelete="SET NULL"), nullable=True, index=True)
    variant_parameters: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft", index=True)
    tags: Mapped[list] = mapped_column(JSON, default=list)
    parameters: Mapped[list] = mapped_column(JSON, default=list)
    xml_status: Mapped[str] = mapped_column(String(20), default="unknown")
    sim_status: Mapped[str] = mapped_column(String(20), default="unknown")
    sim_dirty: Mapped[bool] = mapped_column(Boolean, default=False)
    rmse_longitudinal: Mapped[float | None] = mapped_column(Float, nullable=True)
    rmse_lateral: Mapped[float | None] = mapped_column(Float, nullable=True)
    # R14a: kiểm tra vật lý quỹ đạo esmini, chỉ cảnh báo. Nullable để ensure_schema thêm được vào DB cũ.
    physics_status: Mapped[str | None] = mapped_column(String(20), nullable=True, default="unknown")
    physics_checks: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # R51: mức xung đột và TTC nhỏ nhất đo trên quỹ đạo esmini; null khi chưa có quỹ đạo.
    conflict_level: Mapped[str | None] = mapped_column(String(20), nullable=True)
    min_ttc: Mapped[float | None] = mapped_column(Float, nullable=True)
    xosc_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    xodr_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    event: Mapped[Event] = relationship(back_populates="scenario")


class ScenarioVariantJob(Base):
    __tablename__ = "scenario_variant_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    source_scenario_id: Mapped[str] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"), index=True)
    requested_by: Mapped[str] = mapped_column(String(100))
    values: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    scenario_id: Mapped[str | None] = mapped_column(ForeignKey("scenarios.id", ondelete="SET NULL"), nullable=True)
    # R51: job của một lần bấm sinh lô dùng chung batch_id; selection ghi mức dự đoán và cờ miền nới.
    batch_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    selection: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ParameterAssist(Base):
    """Một lần gọi LLM gợi ý tham số (R47), kể cả lần lỗi. Không cập nhật đè."""
    __tablename__ = "parameter_assists"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    scenario_id: Mapped[str] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20), default="intent")
    prompt_text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30))
    error_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    prompt_version: Mapped[str] = mapped_column(String(20))
    request_context: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    tool_calls: Mapped[list] = mapped_column(JSON, default=list)
    raw_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    proposal: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    validation: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    requested_by: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    scenario_id: Mapped[str] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"), index=True)
    decision: Mapped[str] = mapped_column(String(30))
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class ReviewSimulation(Base):
    __tablename__ = "review_simulations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    scenario_id: Mapped[str] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"), index=True)
    requested_by: Mapped[str] = mapped_column(String(100))
    simulator: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    physics_result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    origin: Mapped[str | None] = mapped_column(String(20), nullable=True)
    priority: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    media_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    physics_history: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CarlaEndpoint(Base):
    __tablename__ = "carla_endpoints"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    state: Mapped[str] = mapped_column(String(20), default="idle")
    owner: Mapped[str | None] = mapped_column(String(36), nullable=True)
    interactive_streak: Mapped[int | None] = mapped_column(Integer, nullable=True)
