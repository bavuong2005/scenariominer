"""Pipeline seam: worker gọi `PipelineAdapter.run(...) -> PipelineResult`.

`MockPipeline` giữ cho dev/clone mới; `RealPipeline` chạy `pipeline_core` trên dữ liệu AV2.
Hợp đồng `PipelineResult` mô tả ở `docs/data_model.md` (mục Kết quả pipeline).
"""
import json
import math
import os
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .pipeline_core import CARLA_UNSUPPORTED_TYPES
from .pipeline_core.generate import SimulationOutcome

ProgressFn = Callable[[str, int], None]
TRAJECTORY_FILE = "trajectory.json"     # quỹ đạo esmini cạnh scenario.xosc, web phát lại
LOG_TRACKS_FILE = "log_tracks.json"     # log gốc quanh sự kiện cạnh scenario gốc c2 (R56)


@dataclass
class PipelineEvent:
    event_type: str
    scene_id: str
    start_time: float
    end_time: float
    confidence: float | None
    parameters: list[dict]
    track_ids: list[str] = field(default_factory=list)
    ego_track_id: str | None = None
    ego_is_proxy: bool | None = None
    detector_name: str | None = None
    detector_version: str | None = None
    detector_config: dict | None = None
    tags: list[str] = field(default_factory=list)
    xosc: str | None = None              # None => không có .xosc thật (mock hoặc không sinh được)
    xodr: str | None = None
    logical: dict | None = None
    simulation: SimulationOutcome | None = None
    log_tracks: dict | None = None       # R56: `log_tracks.json` cạnh scenario gốc c2


@dataclass
class SceneError:
    scene_id: str
    reason: str


@dataclass
class PipelineResult:
    scene_count: int
    events: list[PipelineEvent]
    scene_errors: list[SceneError] = field(default_factory=list)
    processing_seconds: float | None = None
    dropped_events: int = 0
    ml_rejected: int | None = None       # rule_ml: ca nghi ngờ bị model loại; None với rule
    town05_filtered: int = 0
    town05_filter_reasons: list[dict] = field(default_factory=list)
    geometry_rejected: list[dict] | None = None   # R55: {scene_id, event_type, track_ids, reason}; None với mock


DETECTOR_BASELINES = ("rule", "rule_ml")   # R1a: luật 4.4.0 | luật nới lỏng + ML


class PipelineError(Exception):
    """Lỗi dữ liệu/đầu vào: không retry tự động (R32). Thông điệp không chứa path (R27)."""


class PipelineAdapter:
    def run(self, *, run_id: str, dataset: str, dataset_path: str | None,
            max_scenes: int, event_types: list[str],
            progress: ProgressFn, detector_baseline: str = "rule") -> PipelineResult:
        raise NotImplementedError


class MockPipeline(PipelineAdapter):
    """Deterministic development adapter; outputs are labeled as mock in API/UI. Bỏ qua `detector_baseline`."""
    def run(self, *, run_id, dataset, dataset_path, max_scenes, event_types, progress, detector_baseline="rule"):
        progress("normalize", 15)
        progress("detect", 40)
        events = []
        examples = {
            "cut_in": [("start_time", "Thời điểm bắt đầu", "s", 4.4, 3.0, 6.0),
                       ("lane_change_duration", "Thời gian đổi làn", "s", 2.3, 1.5, 3.5),
                       ("initial_gap", "Khoảng cách ban đầu", "m", 45, 25, 60),
                       ("ego_speed", "Tốc độ ego", "m/s", 15, 10, 22)],
            "hard_braking": [("start_time", "Thời điểm bắt đầu", "s", 8.1, 6.0, 10.0),
                             ("deceleration", "Gia tốc chậm dần", "m/s²", 5.2, 3.0, 7.0)],
            "pedestrian_crossing": [("start_time", "Thời điểm bắt đầu", "s", 3.2, 2.0, 5.0),
                                    ("pedestrian_speed", "Tốc độ người đi bộ", "m/s", 1.4, 0.8, 2.0)],
            "oncoming_intrusion": [("start_time", "Thời điểm bắt đầu lấn làn", "s", 2.0, 1.0, 4.0),
                                   ("initial_gap", "Khoảng cách dọc ban đầu", "m", 70, 40, 100),
                                   ("actor_speed", "Tốc độ xe lấn làn", "m/s", 8.0, 5.0, 12.0)],
            "cut_out": [("start_time", "Thời điểm xe trước tách làn", "s", 2.5, 1.5, 4.0),
                        ("initial_gap", "Khoảng cách tới xe trước", "m", 15, 8, 25),
                        ("obstacle_gap", "Khoảng cách tới xe đứng/chậm", "m", 40, 25, 60)]}
        for i, kind in enumerate(event_types):
            params = [dict(key=k, label=label, unit=unit, observed=value,
                           range_min=minimum, range_max=maximum, range_source="suggested")
                      for k, label, unit, value, minimum, maximum in examples[kind]]
            events.append(PipelineEvent(kind, f"mock-scene-{i + 1:03}", 2.0 + i, 4.0 + i,
                                        0.91 - i * 0.03, params))
        progress("parameters", 70)
        progress("generate_and_sim", 90)
        return PipelineResult(min(max_scenes, max(1, len(events))), events)


AV2_SPLITS = {"av2_val": "val", "av2_train": "train"}


def _json_safe(o):
    """Bỏ NaN/inf và kiểu numpy để lưu JSON vào PostgreSQL (JSON chuẩn không có Infinity)."""
    if isinstance(o, dict):
        return {str(k): _json_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_safe(v) for v in o]
    if hasattr(o, "item") and not isinstance(o, (str, bytes)):
        o = o.item()
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


def library_tags(logical: dict, cfg) -> list[str]:
    """Tag theo `scenario_library.csv` (notebook 03 cell 18), trừ tên loại event (đã có trường riêng)."""
    t = ["ego_tong_hop" if logical.get("ego_synthetic") else "ego_tu_log"]
    if logical.get("curved"):
        t.append("duong_cong")
    kind = logical.get("event_type")
    if kind == "cut_in" and logical.get("lat0") is not None:
        t.append("chen_trai" if logical["lat0"] > 0 else "chen_phai")
    if kind == "hard_braking" and logical.get("brake_decel") is not None:
        t.append("phanh_rat_gap" if logical["brake_decel"] > cfg["BRAKE_VERY_HARD"] else "phanh_gap")
    if logical.get("severity") == "emergency":
        t.append("phanh_khan_cap")
    if kind == "cut_out" and logical.get("exit_side"):
        t.append("tach_trai" if logical["exit_side"] == "left" else "tach_phai")
    if kind == "oncoming_intrusion" and logical.get("intrusion_depth") is not None:
        t.append("lan_sau" if logical["intrusion_depth"] >= cfg["LANE_W"] else "lan_mot_phan")
    if kind in CARLA_UNSUPPORTED_TYPES:
        t.append("town05_chua_ho_tro")   # R59: không qua preflight Town05, chưa có bản CARLA
    return t


def conflict_tags(level: str | None, ego_synthetic: bool) -> list[str]:
    """`xung_dot_*` khi esmini cho thấy va chạm / TTC ≤ 1,5 s. Ego minh họa => mức xung đột là giả định (R26a)."""
    if ego_synthetic or level not in ("va_cham", "nghiem_trong"):
        return []
    return ["xung_dot_" + level]


def retag_conflict(tags: list[str], level: str | None, ego_synthetic: bool) -> list[str]:
    """Bỏ tag `xung_dot_*` cũ rồi gắn lại theo mức esmini của chính scenario này (R51)."""
    kept = [t for t in tags if not t.startswith("xung_dot_")]
    return kept + conflict_tags(level, ego_synthetic)


def _has_scene_files(d: Path) -> bool:
    sid = d.name
    return (d / f"scenario_{sid}.parquet").is_file() and (d / f"log_map_archive_{sid}.json").is_file()


class RealPipeline(PipelineAdapter):
    """AV2 → chuẩn hóa → phát hiện → tham số → `.xosc` + esmini (một lần chạy thử mỗi event)."""

    def __init__(self, *, av2_root: Path, esmini_bin: str | None = None,
                 detector_cfg=None, generator_cfg=None, candidate_model_path: Path | None = None):
        from .pipeline_core.detect import DETECTOR_CFG
        from .pipeline_core.logical import GENERATOR_CFG
        from .pipeline_core.simulate import find_esmini

        self.av2_root = Path(av2_root).resolve()
        self.esmini = find_esmini(esmini_bin)
        self.detector_cfg = detector_cfg or DETECTOR_CFG
        self.generator_cfg = generator_cfg or GENERATOR_CFG
        self.candidate_model_path = candidate_model_path

    @classmethod
    def from_env(cls) -> "RealPipeline":
        from .config import AV2_DATA_ROOT, CANDIDATE_MODEL_PATH, ESMINI_BIN
        return cls(av2_root=AV2_DATA_ROOT, esmini_bin=ESMINI_BIN, candidate_model_path=CANDIDATE_MODEL_PATH)

    def load_candidate_model(self, event_types: list[str]):
        """Nạp model và kiểm tra đủ các loại đã chọn. Lỗi => PipelineError (không retry)."""
        from .pipeline_core.candidate_filter import CandidateModel, CandidateModelError

        if self.candidate_model_path is None:
            raise PipelineError("Chưa có model ML cho detector đã chọn.")
        try:
            model = CandidateModel.load(self.candidate_model_path)
            model.require(event_types)
        except CandidateModelError as exc:
            raise PipelineError(str(exc)) from exc
        return model

    @staticmethod
    def _apply_ml(pe: PipelineEvent, model, probability: float) -> None:
        from .pipeline_core import DETECTOR_VERSION
        from .pipeline_core.candidate_filter import ML_DETECTOR_NAME

        pe.confidence = round(probability, 4)
        pe.detector_name = ML_DETECTOR_NAME
        pe.detector_version = f"{DETECTOR_VERSION}+ml.{model.version}"
        pe.detector_config = {**(pe.detector_config or {}), "ml": model.config(pe.event_type)}

    # --- đọc dữ liệu -------------------------------------------------------------------------
    def resolve_scene_root(self, dataset: str, dataset_path: str | None) -> Path:
        if dataset not in AV2_SPLITS:
            raise PipelineError("Pipeline thật chỉ đọc av2_val/av2_train; dataset nội bộ chưa có đăng ký nguồn.")
        root = (self.av2_root / (dataset_path or AV2_SPLITS[dataset])).resolve()
        if not root.is_relative_to(self.av2_root):
            raise PipelineError("Thư mục dataset không hợp lệ.")
        if not root.is_dir():
            raise PipelineError("Không tìm thấy thư mục dữ liệu AV2 đã cấu hình.")
        return root

    @staticmethod
    def list_scenes(root: Path, max_scenes: int) -> list[Path]:
        if _has_scene_files(root):
            return [root]
        names = sorted(e.name for e in os.scandir(root) if e.is_dir())
        out = []
        for name in names:
            d = root / name
            if _has_scene_files(d):
                out.append(d)
                if len(out) >= max_scenes:
                    break
        return out

    # --- một event -----------------------------------------------------------------------------
    def _to_event(self, ev: dict, logical: dict | None, reason: str | None, cfg=None) -> PipelineEvent:
        from .pipeline_core import DETECTOR_NAME, DETECTOR_VERSION
        from .pipeline_core.detect import config_snapshot
        from .pipeline_core.parameters import build_parameters

        dt = self.detector_cfg["DT"]
        track_ids = [str(ev["actor_id"])]
        if ev.get("other_id") is not None:
            track_ids.append(str(ev["other_id"]))
        if ev.get("obstacle_id") is not None:          # R58: xe đứng/chậm của cut-out
            track_ids.append(str(ev["obstacle_id"]))
        ego_id = ev.get("other_id") if ev["event_type"] in ("cut_in", "cut_out", "oncoming_intrusion") else None
        tags = [str(ev["city"])] if ev.get("city") else []
        params = []
        if logical is not None:
            ego_id = logical.get("ego_id")
            if ego_id is not None and str(ego_id) not in track_ids:
                track_ids.append(str(ego_id))
            params = build_parameters(logical, self.generator_cfg)
            tags += library_tags(logical, self.generator_cfg)
        if ev.get("near_edge"):
            tags.append("near_edge")
        sim = SimulationOutcome(failure_reason=reason) if reason else None
        return PipelineEvent(
            event_type=ev["event_type"], scene_id=ev["scenario_id"],
            start_time=round(ev["t_start"] * dt, 3), end_time=round(ev["t_end"] * dt, 3),
            confidence=None, parameters=params, track_ids=track_ids,
            ego_track_id=None if ego_id is None else str(ego_id),
            ego_is_proxy=(ego_id is None) or (str(ego_id) != "AV"),
            detector_name=DETECTOR_NAME, detector_version=DETECTOR_VERSION,
            detector_config=config_snapshot(cfg or self.detector_cfg), tags=tags,
            logical=_json_safe(logical) if logical is not None else None, simulation=sim)

    def _generate(self, pe: PipelineEvent, *, trk=None, mp: dict | None = None) -> str | None:
        """Sinh và chạy thử. Trả lý do nếu event bị bỏ vì không dựng/chạy được trên bản đồ AV2 (R55), không thì None."""
        from .pipeline_core.generate import RoadGeometryRejectedError, generate_and_simulate
        from .pipeline_core.parameters import missing_for_xosc

        if pe.logical is None:
            return None
        missing = missing_for_xosc(pe.event_type, pe.parameters)
        if missing:
            pe.simulation = SimulationOutcome(
                failure_reason="Không sinh được file kịch bản: thiếu tham số đo từ log (" + ", ".join(missing) + ").")
            return None
        try:
            from .pipeline_core.validators import validate_ranges

            validate_ranges(pe.parameters)
            g = generate_and_simulate(pe.logical, self.esmini, self.generator_cfg, trk=trk, mp=mp)
        except RoadGeometryRejectedError as exc:
            return exc.reason
        except ValueError as exc:
            pe.simulation = SimulationOutcome(failure_reason=str(exc))
            return None
        except Exception as exc:  # một event lỗi không hủy Run
            pe.simulation = SimulationOutcome(failure_reason=f"Lỗi sinh .xosc: {type(exc).__name__}")
            return None
        pe.xosc, pe.xodr, pe.simulation, pe.log_tracks = g.xosc, g.xodr, g.simulation, g.log_tracks
        pe.tags += conflict_tags(g.simulation.conflict_level, bool(pe.logical.get("ego_synthetic")))
        return None

    # --- run --------------------------------------------------------------------------------------
    def run(self, *, run_id, dataset, dataset_path, max_scenes, event_types, progress, detector_baseline="rule"):
        from .pipeline_core.candidate_filter import candidate_features, loose_cfg
        from .pipeline_core.detect import EVENT_TYPES, SceneReadError, process_scenario
        from .pipeline_core.logical import extract_logical, plausibility

        t0 = time.monotonic()
        wanted = [t for t in event_types if t in EVENT_TYPES]
        if not wanted:
            raise PipelineError("Không có loại tình huống hợp lệ.")
        if detector_baseline not in DETECTOR_BASELINES:
            raise PipelineError("Detector baseline không hợp lệ.")
        model = self.load_candidate_model(wanted) if detector_baseline == "rule_ml" else None
        # R25a: luật nới lỏng chỉ tìm ca nghi ngờ, model quyết định giữ ca nào
        cfg = self.detector_cfg if model is None else loose_cfg(self.detector_cfg)
        ml_rejected = 0
        root = self.resolve_scene_root(dataset, dataset_path)
        scenes = self.list_scenes(root, max_scenes)
        if not scenes:
            raise PipelineError("Thư mục dữ liệu không có scenario AV2 nào.")
        progress("normalize", 10)

        events: list[PipelineEvent] = []
        scene_ctx: dict[str, tuple] = {}
        errors: list[SceneError] = []
        dropped = 0
        last = -1
        for i, sdir in enumerate(scenes, 1):
            try:
                sr = process_scenario(sdir, cfg, wanted, lane_filter=model is None)
            except SceneReadError as exc:
                errors.append(SceneError(sdir.name, exc.reason))
                continue
            except Exception as exc:
                errors.append(SceneError(sdir.name, f"process_error: {type(exc).__name__}"))
                continue
            scene_ctx[sr.scene_id] = (sr.trk, sr.mp)
            for j, ev in enumerate(sr.events):
                ev["event_id"] = f"{sr.scene_id}-{j}"
                if plausibility(ev, self.generator_cfg):
                    dropped += 1
                    continue
                probability = None
                if model is not None:
                    try:
                        probability = model.score(ev["event_type"], candidate_features(ev, sr.trk, sr.mp))
                    except Exception as exc:
                        raise PipelineError(f"Model ML lỗi khi chấm ứng viên ({type(exc).__name__}).") from exc
                    if not model.keep(ev["event_type"], probability):
                        ml_rejected += 1
                        continue
                logical, reason = None, None
                try:
                    logical = extract_logical(ev, sr.trk, self.generator_cfg)
                except Exception as exc:
                    reason = f"Không trích được tham số: {type(exc).__name__}"
                pe = self._to_event(ev, logical, reason, cfg)
                if probability is not None:
                    self._apply_ml(pe, model, probability)
                events.append(pe)
            value = 10 + int(55 * i / len(scenes))
            if value != last:
                progress("detect", value)
                last = value

        progress("parameters", 66)
        n = max(len(events), 1)
        last = -1
        kept: list[PipelineEvent] = []
        geometry_rejected: list[dict] = []
        for k, pe in enumerate(events, 1):
            trk, mp = scene_ctx.get(pe.scene_id, (None, None))
            reason = self._generate(pe, trk=trk, mp=mp)
            if reason is None:
                kept.append(pe)
            else:                          # R55: không quay về đường thẳng, bỏ event khỏi Run
                geometry_rejected.append({"scene_id": pe.scene_id, "event_type": pe.event_type,
                                          "track_ids": list(pe.track_ids), "reason": reason})
            value = 70 + int(18 * k / n)   # 90–99 is reserved for the worker's Town05 admission gate
            if value != last:
                progress("generate_and_sim", value)
                last = value
        return PipelineResult(scene_count=len(scenes) - len(errors), events=kept, scene_errors=errors,
                              processing_seconds=round(time.monotonic() - t0, 2), dropped_events=dropped,
                              ml_rejected=ml_rejected if model is not None else None,
                              geometry_rejected=geometry_rejected)


def revalidate(xosc_path: Path, logical: dict | None, esmini_bin: str | None) -> SimulationOutcome:
    """Chạy lại esmini cho một scenario đã lưu (nút **Chạy thử trong esmini**, R12)."""
    from .pipeline_core.generate import simulate_file
    from .pipeline_core.simulate import find_esmini
    from .pipeline_core.validators import validate_concrete

    if logical:
        try:
            validate_concrete(logical, straight_template=logical.get("road_geometry") != "av2_c2")
        except ValueError as exc:
            return SimulationOutcome(failure_reason=str(exc))

    return simulate_file(xosc_path, logical, find_esmini(esmini_bin))


def get_pipeline(is_mock: bool) -> PipelineAdapter:
    return MockPipeline() if is_mock else RealPipeline.from_env()


def iter_artifacts(pe: PipelineEvent) -> Iterable[tuple[str, str]]:
    """(tên file, nội dung) cần lưu cạnh scenario."""
    if pe.xosc is not None:
        yield "scenario.xosc", pe.xosc
    if pe.xodr is not None:
        from .pipeline_core.xosc_gen import ROAD_FILE_NAME
        yield ROAD_FILE_NAME, pe.xodr
    if pe.simulation is not None and pe.simulation.log:
        yield "simulation.log", pe.simulation.log
    if pe.simulation is not None and pe.simulation.trajectory is not None:
        yield TRAJECTORY_FILE, json.dumps(pe.simulation.trajectory, allow_nan=False)
    if pe.log_tracks is not None:
        yield LOG_TRACKS_FILE, json.dumps(pe.log_tracks, allow_nan=False)
