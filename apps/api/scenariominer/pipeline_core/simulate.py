"""Chạy esmini và đo sai số tái hiện (port từ notebook 03, cell 4 và 12).

Hai trạng thái tách biệt (R14): `xml_valid` = esmini nạp được file, `sim_ok` = chạy hết thời lượng không lỗi.
"""
import math
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd

from .logical import GENERATOR_CFG

BENIGN = ("3d model", "model_id", "model id", ".osgb")   # thiếu model 3D không ảnh hưởng chạy headless
# R55: esmini nạp connecting road cụt rồi tra làn tại s = chiều dài road + 1e-6 => lỗi làm tròn, không phải lỗi kịch bản.
_S_BEYOND = re.compile(r"getlanesectionidxbys: s ([0-9.eE+-]+) is beyond the road length ([0-9.eE+-]+)")
S_BEYOND_TOL_M = 1e-3


def is_benign_error(line: str) -> bool:
    low = line.lower()
    if any(b in low for b in BENIGN):
        return True
    m = _S_BEYOND.search(low)
    return bool(m) and float(m.group(1)) - float(m.group(2)) <= S_BEYOND_TOL_M


def find_esmini(explicit: str | None = None) -> Path | None:
    """Trả đường dẫn esmini nếu có. Không dò thư mục riêng của máy dev."""
    for cand in (explicit, shutil.which("esmini")):
        if cand and Path(cand).is_file():
            return Path(cand)
    return None


def dat2csv_for(esmini: Path) -> Path:
    return esmini.with_name("dat2csv.exe" if esmini.suffix == ".exe" else "dat2csv")


def xml_well_formed(path: Path) -> bool:
    try:
        ET.parse(path)
        return True
    except ET.ParseError:
        return False


def run_esmini(xosc_path: Path, duration: float, esmini: Path, cfg=GENERATOR_CFG) -> dict:
    """Chạy esmini headless trong thư mục tạm; trả `xml_valid`, `sim_ok`, `errors`, `log`, `sim` (DataFrame)."""
    out = dict(returncode=None, xml_valid=False, sim_ok=False, errors="", log="", sim=None)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        dat, log, csv = tmp / "sim.dat", tmp / "sim.log", tmp / "sim.csv"
        r = subprocess.run([str(esmini), "--headless", "--osc", str(xosc_path.resolve()), "--record", str(dat),
                            "--fixed_timestep", str(cfg["SIM_STEP"]), "--logfile_path", str(log), "--disable_stdout"],
                           cwd=xosc_path.parent, capture_output=True, text=True, timeout=cfg["ESMINI_TIMEOUT_S"])
        out["returncode"] = r.returncode
        txt = log.read_text(errors="ignore") if log.exists() else (r.stdout + r.stderr)
        out["log"] = txt
        errs = [ln for ln in txt.splitlines() if "[error]" in ln.lower() and not is_benign_error(ln)]
        out["errors"] = " | ".join(errs[:3])
        out["xml_valid"] = ("Loading" in txt or "Loaded" in txt) and not any(
            k in e.lower() for e in errs for k in ("xml", "pars"))
        if r.returncode == 0 and dat.exists():
            subprocess.run([str(dat2csv_for(esmini)), str(dat)], cwd=tmp, capture_output=True, timeout=60)
            if csv.exists():
                sim = pd.read_csv(csv, skipinitialspace=True)
                sim.columns = [c.strip() for c in sim.columns]
                out["sim"] = sim
                out["sim_ok"] = bool(sim.time.max() >= duration - 0.2 and not errs)
    return out


TRAJ_FIELDS = ("t", "x", "y", "h", "speed")


def sim_to_trajectory(sim: pd.DataFrame, actor_kind: str) -> dict:
    """Bảng dat2csv của esmini → quỹ đạo gọn cho web phát lại (Ego, Actor, Obstacle và Bg*; số làm tròn 3 chữ số)."""
    entities = {}
    names = [str(n) for n in sim["name"].dropna().unique()]
    bg_names = sorted(n for n in names if n.startswith("Bg"))
    extra = ["Obstacle"] if "Obstacle" in names else []      # R58: xe đứng/chậm của cut-out
    for name in ("Ego", "Actor", *extra, *bg_names):
        d = sim[sim.name == name].sort_values("time")
        cols = ["time", "x", "y", "h", "speed"]
        d = d[np.isfinite(d[cols].to_numpy(dtype=float)).all(axis=1)]   # bỏ mẫu NaN/inf (JSON chuẩn không có)
        if (name.startswith("Bg") or name == "Obstacle") and d.empty:
            continue
        entities[name] = {f: [round(float(v), 3) for v in d["time" if f == "t" else f]] for f in TRAJ_FIELDS}
    ego_t = np.asarray(entities["Ego"]["t"])
    steps = np.diff(ego_t)
    steps = steps[steps > 0]
    return {"dt": round(float(steps.min()), 3) if steps.size else 0.0,
            "duration": float(ego_t.max()) if ego_t.size else 0.0,
            "actor_kind": actor_kind, "entities": entities}


def min_ttc(sim, actor_is_ped=False, cfg=GENERATOR_CFG):
    """(khoảng cách nhỏ nhất, TTC nhỏ nhất, có va chạm) — notebook 03 cell 10.

    TTC dọc theo làn của ego (giả thiết vận tốc không đổi); va chạm = chồng lấn hộp bao. Có thực thể `Obstacle`
    (cut-out, R58) thì xét cả Ego–Obstacle và lấy mức nặng nhất.
    """
    out = _min_ttc_pair(sim, "Actor", actor_is_ped, cfg)
    if "Obstacle" in set(sim["name"].dropna().astype(str)):
        d, t, c = _min_ttc_pair(sim, "Obstacle", False, cfg)
        out = (min(out[0], d), min(out[1], t), out[2] or c)
    return out


def _min_ttc_pair(sim, target, actor_is_ped=False, cfg=GENERATOR_CFG):
    e = sim[sim.name == "Ego"].set_index("time")
    a = sim[sim.name == target].set_index("time")
    tt = e.index.intersection(a.index)
    e, a = e.loc[tt], a.loc[tt]
    rx = a.x.values - e.x.values
    ry = a.y.values - e.y.values
    eh = e.h.values
    c, s = np.cos(eh), np.sin(eh)
    dx = rx * c + ry * s
    dy = -rx * s + ry * c
    a_len = cfg["PED_SIZE"] if actor_is_ped else cfg["VEH_LEN"]
    a_wid = cfg["PED_SIZE"] if actor_is_ped else cfg["VEH_WID"]
    half_l = (cfg["VEH_LEN"] + a_len) / 2
    half_w = (cfg["VEH_WID"] + a_wid) / 2
    collision = bool(((np.abs(dx) < half_l) & (np.abs(dy) < half_w)).any())
    ahead = (dx > 0) & (np.abs(dy) < half_w)                   # actor phía trước, nằm trên đường đi của ego
    closing = e.speed.values - a.speed.values * np.cos(a.h.values - e.h.values)
    ttc = np.where(ahead & (closing > 0.1), np.maximum(dx - half_l, 0) / np.maximum(closing, 0.1), np.inf)
    return float(np.hypot(dx, dy).min()), float(ttc.min()), collision


def ttc_level(ttc, collision, cfg=GENERATOR_CFG):
    if collision:
        return "va_cham"
    if ttc <= cfg["TTC_SERIOUS"]:
        return "nghiem_trong"
    if ttc <= cfg["TTC_SLIGHT"]:
        return "nhe"
    return "khong"


def fidelity(p, sim):
    ego = sim[sim.name == "Ego"].set_index("time")
    act = sim[sim.name == "Actor"].set_index("time")
    t = np.array(p["log_t"])
    log_rel = np.array(p["log_rel"])
    tt = np.intersect1d(np.round(ego.index.values, 2), np.round(t, 2))
    if len(tt) < 3:
        return dict(ade=np.nan, fde=np.nan, ade_lon=np.nan, ade_lat=np.nan, rmse_lon=np.nan, rmse_lat=np.nan,
                    min_dist=np.nan)
    ego = ego.set_axis(np.round(ego.index.values, 2)).loc[tt]
    act = act.set_axis(np.round(act.index.values, 2)).loc[tt]
    rx = act.x.values - ego.x.values
    ry = act.y.values - ego.y.values
    h0 = float(ego.h.iloc[0])
    c, s = math.cos(h0), math.sin(h0)
    sim_rel = np.c_[rx * c + ry * s, -rx * s + ry * c]
    lg = log_rel[np.isin(np.round(t, 2), tt)]
    err = sim_rel - lg
    d = np.linalg.norm(err, axis=1)
    return dict(ade=float(d.mean()), fde=float(d[-1]), ade_lon=float(np.abs(err[:, 0]).mean()),
                ade_lat=float(np.abs(err[:, 1]).mean()),
                rmse_lon=float(np.sqrt((err[:, 0] ** 2).mean())),
                rmse_lat=float(np.sqrt((err[:, 1] ** 2).mean())), min_dist=float(np.linalg.norm(sim_rel, axis=1).min()))


CONFLICT_ORDER = {"khong": 0, "nhe": 1, "nghiem_trong": 2, "va_cham": 3}


def conflict_match(level_a: str, level_b: str) -> dict:
    """So sánh mức xung đột theo thứ tự khong < nhe < nghiem_trong < va_cham (R45)."""
    diff = abs(CONFLICT_ORDER.get(level_a, 0) - CONFLICT_ORDER.get(level_b, 0))
    return {"exact": diff == 0, "within_one": diff <= 1, "level_diff": diff}


def ttc_error(ttc_a: float | None, ttc_b: float | None) -> float | None:
    """Chỉ tính |TTC_a - TTC_b| khi cả hai đều hữu hạn; một bên inf/None trả None (R45)."""
    if ttc_a is None or ttc_b is None:
        return None
    if not (math.isfinite(ttc_a) and math.isfinite(ttc_b)):
        return None
    return round(abs(float(ttc_a) - float(ttc_b)), 4)


def _safety_from_rel(t: np.ndarray, dx: np.ndarray, dy: np.ndarray,
                     actor_is_ped: bool, cfg=GENERATOR_CFG) -> dict:
    if len(t) < 2:
        return dict(min_dist=None, min_ttc=None, collision=False, conflict_level="khong")
    a_len = cfg["PED_SIZE"] if actor_is_ped else cfg["VEH_LEN"]
    a_wid = cfg["PED_SIZE"] if actor_is_ped else cfg["VEH_WID"]
    half_l = (cfg["VEH_LEN"] + a_len) / 2
    half_w = (cfg["VEH_WID"] + a_wid) / 2
    collision = bool(((np.abs(dx) < half_l) & (np.abs(dy) < half_w)).any())
    closing = -np.gradient(dx, t)
    ahead = (dx > 0) & (np.abs(dy) < half_w)
    ttc = np.where(ahead & (closing > 0.1), np.maximum(dx - half_l, 0.0) / np.maximum(closing, 0.1), np.inf)
    min_d = float(np.hypot(dx, dy).min())
    min_t = float(ttc.min())
    return dict(
        min_dist=round(min_d, 4),
        min_ttc=round(min_t, 4) if math.isfinite(min_t) else math.inf,
        collision=collision,
        conflict_level=ttc_level(min_t, collision, cfg),
    )


def log_safety_metrics(p: dict, cfg=GENERATOR_CFG) -> dict:
    """Khoảng cách tâm–tâm tối thiểu, TTC tối thiểu và mức xung đột tính trực tiếp trên log (R45)."""
    t = np.asarray(p.get("log_t") or [], dtype=float)
    rel = np.asarray(p.get("log_rel") or [], dtype=float)
    if len(t) < 2 or rel.ndim != 2 or rel.shape[0] != len(t):
        return dict(min_dist=None, min_ttc=None, collision=False, conflict_level="khong")
    return _safety_from_rel(t, rel[:, 0], rel[:, 1], p.get("event_type") == "pedestrian_crossing", cfg)


def trajectory_safety_metrics(traj: dict, cfg=GENERATOR_CFG) -> dict:
    """Khoảng cách tâm–tâm, TTC và mức xung đột từ trajectory.json hoặc CARLA (độc lập hệ tọa độ bản đồ)."""
    ents = traj.get("entities") or {}
    out = _trajectory_pair(ents.get("Ego"), ents.get("Actor"), traj.get("actor_kind") == "pedestrian", cfg)
    if ents.get("Obstacle"):                                   # R58: cut-out xét thêm Ego–Obstacle
        o = _trajectory_pair(ents.get("Ego"), ents["Obstacle"], False, cfg)
        if out["min_dist"] is None:
            return o
        if o["min_dist"] is not None:
            ttc = min(out["min_ttc"], o["min_ttc"])
            collision = out["collision"] or o["collision"]
            out = dict(min_dist=min(out["min_dist"], o["min_dist"]), min_ttc=ttc, collision=collision,
                       conflict_level=ttc_level(ttc, collision, cfg))
    return out


def _trajectory_pair(e, a, actor_is_ped, cfg=GENERATOR_CFG) -> dict:
    if not e or not a or len(e.get("t") or []) < 2 or len(a.get("t") or []) < 2:
        return dict(min_dist=None, min_ttc=None, collision=False, conflict_level="khong")
    te, ta = np.asarray(e["t"], dtype=float), np.asarray(a["t"], dtype=float)
    lo, hi = max(te[0], ta[0]), min(te[-1], ta[-1])
    t = te[(te >= lo) & (te <= hi)]
    if len(t) < 2:
        return dict(min_dist=None, min_ttc=None, collision=False, conflict_level="khong")
    ex, ey = np.interp(t, te, e["x"]), np.interp(t, te, e["y"])
    eh = np.interp(t, te, e["h"])
    ax, ay = np.interp(t, ta, a["x"]), np.interp(t, ta, a["y"])
    rx, ry = ax - ex, ay - ey
    c, s = np.cos(eh), np.sin(eh)
    dx = rx * c + ry * s
    dy = -rx * s + ry * c
    return _safety_from_rel(t, dx, dy, actor_is_ped, cfg)


def _profile_speed_error(profile: list, entity: dict) -> tuple[float | None, float | None]:
    if not profile or not entity or len(entity.get("t") or []) < 2:
        return None, None
    pt = np.asarray([row[0] for row in profile], dtype=float)
    pv = np.asarray([row[1] for row in profile], dtype=float)
    et = np.asarray(entity["t"], dtype=float)
    ev = np.asarray(entity["speed"], dtype=float)
    keep = (et >= pt.min()) & (et <= pt.max())
    if not keep.any():
        return None, None
    err = ev[keep] - np.interp(et[keep], pt, pv)
    return round(float(np.sqrt((err ** 2).mean())), 4), round(float(np.abs(err).max()), 4)


def trajectory_fidelity(p: dict, traj: dict, cfg=GENERATOR_CFG) -> dict:
    """Đo độ khớp offline Log ↔ esmini (hình học + tốc độ + an toàn) từ logical.json và trajectory.json."""
    ents = traj.get("entities") or {}
    e, a = ents.get("Ego"), ents.get("Actor")
    log_safe = log_safety_metrics(p, cfg)
    sim_safe = trajectory_safety_metrics(traj, cfg)
    out: dict = {
        "ade": None, "fde": None, "rmse_lon": None, "rmse_lat": None,
        "speed_rmse_ego": None, "speed_rmse_actor": None, "speed_max_abs_actor": None,
        "min_dist_log": log_safe["min_dist"], "min_dist_sim": sim_safe["min_dist"],
        "min_dist_error_abs": None, "min_dist_error_rel": None,
        "min_ttc_log": log_safe["min_ttc"] if log_safe["min_ttc"] is not None and math.isfinite(log_safe["min_ttc"]) else None,
        "min_ttc_sim": sim_safe["min_ttc"] if sim_safe["min_ttc"] is not None and math.isfinite(sim_safe["min_ttc"]) else None,
        "min_ttc_error": ttc_error(log_safe["min_ttc"], sim_safe["min_ttc"]),
        "conflict_log": log_safe["conflict_level"], "conflict_sim": sim_safe["conflict_level"],
        "conflict_match": conflict_match(log_safe["conflict_level"], sim_safe["conflict_level"]),
    }
    if log_safe["min_dist"] is not None and sim_safe["min_dist"] is not None:
        d_err = abs(sim_safe["min_dist"] - log_safe["min_dist"])
        out["min_dist_error_abs"] = round(d_err, 4)
        out["min_dist_error_rel"] = round(d_err / max(log_safe["min_dist"], 0.1), 4)
    if e and a and len(e.get("t") or []) >= 3 and len(a.get("t") or []) >= 3:
        lt = np.asarray(p.get("log_t") or [], dtype=float)
        lrel = np.asarray(p.get("log_rel") or [], dtype=float)
        te, ta = np.asarray(e["t"], dtype=float), np.asarray(a["t"], dtype=float)
        lo, hi = max(te[0], ta[0], lt[0] if len(lt) else 0.0), min(te[-1], ta[-1], lt[-1] if len(lt) else 0.0)
        keep = (lt >= lo) & (lt <= hi) if len(lt) else np.array([], dtype=bool)
        if keep.sum() >= 3 and lrel.ndim == 2:
            t_eval = lt[keep]
            rx = np.interp(t_eval, ta, a["x"]) - np.interp(t_eval, te, e["x"])
            ry = np.interp(t_eval, ta, a["y"]) - np.interp(t_eval, te, e["y"])
            h0 = float(e["h"][0])
            c, s = math.cos(h0), math.sin(h0)
            sim_rel = np.c_[rx * c + ry * s, -rx * s + ry * c]
            err = sim_rel - lrel[keep]
            d = np.linalg.norm(err, axis=1)
            out.update(
                ade=round(float(d.mean()), 4),
                fde=round(float(d[-1]), 4),
                rmse_lon=round(float(np.sqrt((err[:, 0] ** 2).mean())), 4),
                rmse_lat=round(float(np.sqrt((err[:, 1] ** 2).mean())), 4),
            )
        if not p.get("ego_synthetic"):
            out["speed_rmse_ego"], _ = _profile_speed_error(p.get("ego_profile") or [], e)
        out["speed_rmse_actor"], out["speed_max_abs_actor"] = _profile_speed_error(p.get("actor_profile") or [], a)
    return out
