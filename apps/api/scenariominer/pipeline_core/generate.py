"""Sinh `.xosc` cho một kịch bản logic và chạy thử esmini một lần (bước `generate_and_sim`)."""
import math
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .logical import GENERATOR_CFG
from .physics_check import check_trajectory
from .simulate import fidelity, min_ttc, run_esmini, sim_to_trajectory, ttc_level, xml_well_formed
from .xosc_gen import ROAD_FILE_NAME, build_xosc, write_road

ESMINI_MISSING = "Máy chạy chưa có esmini nên chưa chạy thử được."
ESMINI_TIMEOUT = "esmini không chạy xong trong thời gian cho phép."
ESMINI_UNAVAILABLE = "Không chạy được esmini trên máy này."

# Đường dẫn tuyệt đối (POSIX hoặc Windows) trong dòng log; giữ lại tên file (R27).
_ABS_PATH = re.compile(r"(?:[A-Za-z]:)?[\\/](?:[^\s\\/|:\"']+[\\/])+([^\s\\/|:\"']+)")


def scrub_paths(text: str) -> str:
    return _ABS_PATH.sub(r"\1", text)


@dataclass
class SimulationOutcome:
    xml_status: str = "unknown"          # unknown | valid | invalid
    sim_status: str = "unknown"          # unknown | passed | failed
    rmse_longitudinal: float | None = None
    rmse_lateral: float | None = None
    conflict_level: str | None = None    # khong | nhe | nghiem_trong | va_cham (min_ttc trên mô phỏng)
    min_ttc: float | None = None         # TTC nhỏ nhất (s) trên mô phỏng; None khi không tiếp cận (R51)
    trajectory: dict | None = None       # quỹ đạo esmini (sim_to_trajectory) để web phát lại
    physics: dict | None = None          # kiểm tra vật lý quỹ đạo (R14a), chỉ là cảnh báo
    failure_reason: str | None = None
    log: str | None = None


class RoadGeometryRejectedError(Exception):
    """R55: kịch bản gốc không dựng/chạy được trên bản đồ AV2 => bỏ event, không quay về đường thẳng.
    `reason` không chứa path (R27)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass
class Generated:
    xosc: str | None
    xodr: str | None
    simulation: SimulationOutcome
    log_tracks: dict | None = None       # R56: log gốc quanh sự kiện (chỉ kịch bản gốc c2)


def _num(v):
    return round(float(v), 4) if v is not None and math.isfinite(v) else None


def simulate_file(xosc_path: Path, logical: dict | None, esmini: Path | None, cfg=GENERATOR_CFG) -> SimulationOutcome:
    """Chạy esmini trên `.xosc` có sẵn (cùng thư mục với `straight_road.xodr`)."""
    if esmini is None:
        ok = xml_well_formed(xosc_path)
        return SimulationOutcome(xml_status="valid" if ok else "invalid", sim_status="unknown",
                                 failure_reason=ESMINI_MISSING if ok else "File .xosc không phải XML hợp lệ.")
    duration = float(logical["duration"]) if logical else 0.0
    try:
        r = run_esmini(xosc_path, duration, esmini, cfg)
    except subprocess.TimeoutExpired:
        return SimulationOutcome(sim_status="failed", failure_reason=ESMINI_TIMEOUT)
    except OSError:   # thiếu esmini/dat2csv hoặc không thực thi được
        return SimulationOutcome(sim_status="unknown", failure_reason=ESMINI_UNAVAILABLE)
    out = SimulationOutcome(xml_status="valid" if r["xml_valid"] else "invalid",
                            sim_status="passed" if r["sim_ok"] else "failed", log=r["log"])
    if r["sim"] is not None and logical:
        fid = fidelity(logical, r["sim"])
        out.rmse_longitudinal, out.rmse_lateral = _num(fid["rmse_lon"]), _num(fid["rmse_lat"])
        try:
            _, ttc, collision = min_ttc(r["sim"], logical.get("event_type") == "pedestrian_crossing", cfg)
            out.conflict_level = ttc_level(ttc, collision, cfg)
            out.min_ttc = _num(ttc)
        except (ValueError, KeyError, AttributeError):   # bảng mô phỏng thiếu Ego/Actor hoặc cột
            out.conflict_level = None
        kind = "pedestrian" if logical.get("event_type") == "pedestrian_crossing" else "car"
        try:
            out.trajectory = sim_to_trajectory(r["sim"], kind)
        except (KeyError, AttributeError):   # thiếu cột trong bảng mô phỏng
            out.trajectory = None
        if out.trajectory is not None:
            try:
                out.physics = check_trajectory(out.trajectory, cfg=cfg)
            except (KeyError, ValueError, TypeError, IndexError):   # quỹ đạo dị dạng: để unknown, không làm hỏng lần chạy
                out.physics = None
    if not r["sim_ok"]:
        out.failure_reason = ("esmini báo lỗi: " + scrub_paths(r["errors"])[:300]) if r["errors"] else (
            f"esmini không chạy hết thời lượng (mã thoát {r['returncode']}).")
    return out


def _generate_on_av2_map(logical: dict, esmini: Path | None, cfg, trk, mp: dict) -> Generated:
    """R55: kịch bản gốc trên bản đồ AV2 (c2). Dựng lỗi hoặc esmini không đạt => `RoadGeometryRejectedError`.
    Không có esmini (`sim_status = unknown`) thì giữ bản c2."""
    from .road_geometry import build_c2_scenario
    from .road_geometry.log_view import build_log_tracks

    logical.pop("road_geometry", None)
    if logical.get("ego_synthetic"):
        raise RoadGeometryRejectedError("Ego minh họa không dựng được trên bản đồ AV2.")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        try:
            tracks = build_c2_scenario(logical, trk, mp, d, road_file=ROAD_FILE_NAME)
        except Exception as exc:
            raise RoadGeometryRejectedError(f"Không dựng được kịch bản trên bản đồ AV2 ({type(exc).__name__}).") from exc
        path, road = d / "scenario.xosc", d / ROAD_FILE_NAME
        sim = simulate_file(path, logical, esmini, cfg)
        if sim.sim_status == "failed" or sim.xml_status == "invalid":
            raise RoadGeometryRejectedError("esmini chạy kịch bản trên bản đồ AV2 không đạt: "
                                       + (sim.failure_reason or "không rõ lý do"))
        logical["road_geometry"] = "av2_c2"
        try:
            log_tracks = build_log_tracks(logical, trk, mp, tracks)
        except (KeyError, ValueError, TypeError, IndexError, AttributeError):   # thiếu log thì chỉ mất panel log (R56)
            log_tracks = None
        return Generated(xosc=path.read_text(encoding="utf-8"), xodr=road.read_text(encoding="utf-8"),
                         simulation=sim, log_tracks=log_tracks)


def generate_and_simulate(
    logical: dict,
    esmini: Path | None,
    cfg=GENERATOR_CFG,
    *,
    trk=None,
    mp: dict | None = None,
) -> Generated:
    from .validators import validate_concrete

    on_map = trk is not None and mp is not None
    validate_concrete(logical, straight_template=not on_map)
    if on_map:
        return _generate_on_av2_map(logical, esmini, cfg, trk, mp)

    # Đường thẳng: biến thể (chưa sinh trên bản đồ), scenario cũ. Bản CARLA dựng lại đường thẳng ở nơi khác.
    logical.pop("road_geometry", None)
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        road = write_road(d, cfg)
        path = d / "scenario.xosc"
        build_xosc(logical, cfg, road_file=ROAD_FILE_NAME).write_xml(str(path))
        sim = simulate_file(path, logical, esmini, cfg)
        return Generated(xosc=path.read_text(encoding="utf-8"), xodr=road.read_text(encoding="utf-8"), simulation=sim)
