"""Trang review detector cho MỌI event của detector pipeline (5 loại, detector 4.1.0) trên toàn bộ scene ở DATA_DIR.

    python detector_review_all.py [số tiến trình = 12] [giới hạn scene = tất cả]

Khác `detector_review.py` (60 ca chọn ngẫu nhiên, dựng bằng `method_c.build_case` cả log):
- event lấy thẳng từ `detect.process_scenario` với cả 5 loại, không chọn mẫu;
- kịch bản dựng bằng chính đường của pipeline: `extract_logical` → `build_c2_scenario` (cửa sổ sự kiện) → esmini
  (`simulate_file`), và ghi trạng thái pipeline sẽ gán: giữ / loại plausibility / loại R55 / lỗi tham số. Không chạy
  Town05 preflight (R50) vì không có CARLA ở đây;
- trang HTML chỉ chứa bảng tóm tắt; dữ liệu từng ca nằm ở `detector_review_v4.1_all/<ca>.js`, tải khi mở ca
  (mở được bằng file://).
"""
from __future__ import annotations

import json
import math
import os
import sys
import tempfile
import time
import traceback
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from common import DATA_DIR, ESMINI, OUT_DIR, geometry_tags, map_payload

from scenariominer.pipeline_core import DETECTOR_VERSION, EVENT_TYPES, detect
from scenariominer.pipeline_core.cutin_path import _project_many
from scenariominer.pipeline_core.logical import GENERATOR_CFG, extract_logical, plausibility, series

CFG = detect.DETECTOR_CFG
TAG = f"v{DETECTOR_VERSION.rsplit('.', 1)[0]}_all"          # v4.1_all
OUT_SUB = OUT_DIR / f"detector_review_{TAG}"
HTML_FILE = OUT_DIR / f"detector_review_{TAG}.html"
INDEX_FILE = OUT_SUB / "index.json"
TMP_DIR = OUT_DIR / "_tmp_review_all"
OTHERS_RADIUS = 70.0


def _j(v):
    if isinstance(v, (np.floating, float)):
        return None if not math.isfinite(float(v)) else round(float(v), 3)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def _times(frames, f0):
    return ((np.asarray(frames) - f0) / 10).round(2).tolist()


def _r(a, d=3):
    return [None if not np.isfinite(x) else round(float(x), d) for x in np.asarray(a, float)]


def _wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


# ---------------------------------------------------------------- bằng chứng cho hai loại mới

def evidence_oncoming(trk, mp, ev, f0, f1):
    from scenariominer.pipeline_core import oncoming as oi

    veh = trk[trk.object_type.isin(CFG["VEH_TYPES"]) & (trk.category >= 1)]
    g = veh[veh.track_id == ev["actor_id"]].sort_values("timestep").reset_index(drop=True)
    road, inter = oi._lanes(mp, CFG)
    wrong, mh, own, depth, _ = oi._frames(g, road, inter, CFG)
    fr_all = g.timestep.to_numpy(int)
    frames = np.arange(f0, f1 + 1)
    pos = {int(f): i for i, f in enumerate(fr_all)}
    n = len(frames)
    w, dp, ttc, gap, corr = (np.full(n, np.nan) for _ in range(5))
    o = veh[veh.track_id == ev["other_id"]].set_index("timestep")
    dims = CFG["VEH_DIMS"]
    la, wa = dims.get(g.object_type.iloc[0], dims["vehicle"])
    lo, wo = dims.get(o.object_type.iloc[0], dims["vehicle"]) if len(o) else (4.6, 1.9)
    for k, f in enumerate(frames):
        i = pos.get(int(f))
        if i is None:
            continue
        w[k] = float(wrong[i])
        dp[k] = depth[i] if np.isfinite(depth[i]) else np.nan
        if f in o.index:
            r = o.loc[f]
            ah = mh[i]
            dx, dy = r.x - g.x.iloc[i], r.y - g.y.iloc[i]
            lon, lat = dx * np.cos(ah) + dy * np.sin(ah), -dx * np.sin(ah) + dy * np.cos(ah)
            dh = abs(_wrap(r.heading - ah))
            clos = g.speed_pos.iloc[i] - r.speed_pos * np.cos(dh)
            gp = lon - (la + lo) / 2
            inside = (lon > 0) and abs(lat) <= (wa + wo) / 2 + CFG["OI_CORR_MARGIN"] and dh >= np.radians(CFG["OI_HEAD_ON_DEG"])
            corr[k] = float(inside)
            gap[k] = gp
            if inside and clos > 0.1:
                ttc[k] = max(gp, 0.0) / clos
    with np.errstate(invalid="ignore"):
        flags = [dict(name="Actor ngược chiều (mọi làn chứa xe ngược hướng)", color="#dc2626", on=(w == 1).tolist()),
                 dict(name=f"cách làn đúng chiều ≥ {CFG['OI_DEPTH']} m", color="#f97316", on=(dp >= CFG["OI_DEPTH"]).tolist()),
                 dict(name=f"xe {ev['other_id']} đối đầu trong hành lang", color="#2563eb", on=(corr == 1).tolist()),
                 dict(name=f"TTC ≤ {CFG['OI_TTC']} s", color="#16a34a", on=(ttc <= CFG["OI_TTC"]).tolist())]
    return dict(
        t=_times(frames, f0), left_label="khoảng cách tới làn đúng chiều gần nhất (m)", right_label="TTC (s) / khoảng hở (m/10)",
        series=[dict(name="độ sâu lấn làn", color="#f97316", y=_r(np.clip(dp, 0, 8)), axis="l"),
                dict(name=f"TTC tới xe {ev['other_id']}", color="#16a34a", y=_r(np.clip(ttc, 0, 8)), axis="r"),
                dict(name="khoảng hở đầu–đầu / 10", color="#2563eb", y=_r(np.clip(gap / 10, -1, 8)), axis="r", dash=True)],
        hlines=[dict(y=CFG["OI_DEPTH"], axis="l", label=f"{CFG['OI_DEPTH']} m"),
                dict(y=CFG["OI_TTC"], axis="r", label=f"{CFG['OI_TTC']} s")],
        flags=flags,
        note=(f"R57: Actor (xe category ≥ 1) chạy ≥ {CFG['OI_V_MIN']} m/s, thân xe lệch hướng chuyển động ≤ {CFG['OI_BODY_DEG']:.0f}°, "
              f"nằm trong làn xe AV2 ngoài giao lộ mà mọi làn chứa nó lệch hướng ≥ {CFG['OI_OPP_DEG']:.0f}° so với hướng xe; "
              f"đoạn liên tục ≥ {CFG['OI_MIN_FRAMES'] / 10} s (gộp khe ≤ {CFG['OI_MERGE_GAP']} khung), đi ≥ {CFG['OI_MIN_DIST']:.0f} m, "
              f"có lúc tâm xe cách làn đúng chiều gần nhất ≥ {CFG['OI_DEPTH']} m. Xe bị ảnh hưởng = xe category ≥ 1 chạy "
              f"≥ {CFG['OI_OTHER_V_MIN']} m/s, phía trước Actor, đối đầu (lệch ≥ {CFG['OI_HEAD_ON_DEG']:.0f}°) trong hành lang "
              f"(nửa tổng rộng + {CFG['OI_CORR_MARGIN']} m), TTC ≤ {CFG['OI_TTC']} s trong đoạn lấn và {CFG['OI_POST'] / 10:.0f} s sau. "
              "Độ sâu và TTC cắt ở 8 cho dễ xem."))


def evidence_cut_out(trk, mp, ev, f0, f1):
    from scenariominer.pipeline_core.cutout import _Tr

    veh = trk[trk.object_type.isin(CFG["VEH_TYPES"])]
    tr = {k: _Tr(veh[veh.track_id == ev[k]].sort_values("timestep"), CFG) for k in ("other_id", "actor_id", "obstacle_id")}
    eg, ac, ob = tr["other_id"], tr["actor_id"], tr["obstacle_id"]
    exy, ei = eg.xy()
    hl = eg.H[ei[-1]] if np.isfinite(eg.H[ei[-1]]) else eg.B[ei[-1]]
    path = np.vstack([exy, exy[-1] + CFG["CO_EXT"] * np.array([np.cos(hl), np.sin(hl)])])
    scum = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
    s_ego = np.full(len(eg.X), np.nan)
    s_ego[ei] = scum[:len(ei)]
    frames = np.arange(f0, f1 + 1)

    def proj(o):
        lon, dd, ang = (np.full(len(frames), np.nan) for _ in range(3))
        both = np.array([f for f in frames if eg.ok[f] and o.ok[f]], int)
        if len(both):
            s, d, tang = _project_many(path, scum, np.c_[o.X[both], o.Y[both]], s_ego[both] - 5, s_ego[both] + CFG["CO_LOOK"])
            k = both - f0
            lon[k], dd[k] = s - s_ego[both], d
            ang[k] = np.abs(_wrap(o.H[both] - tang))
        return lon, dd, ang

    lon_a, d_a, ang_a = proj(ac)
    lon_o, d_o, _ = proj(ob)
    v_e = eg.V[frames]
    v_o = ob.V[frames]
    gap = lon_o - (eg.L + ob.L) / 2
    clos = v_e - v_o
    with np.errstate(invalid="ignore", divide="ignore"):
        ttc = np.where((np.abs(d_o) <= CFG["CO_IN_D"]) & (clos > 0.1), np.maximum(gap, 0) / clos, np.nan)
        inp = (lon_a > 0) & (np.abs(d_a) <= CFG["CO_IN_D"]) & (ang_a <= np.radians(CFG["CO_ALIGN_DEG"]))
        out = np.abs(d_a) >= (eg.W + ac.W) / 2 + CFG["CO_OUT_MARGIN"]
        o_in = np.abs(d_o) <= CFG["CO_IN_D"]
        slow = v_o <= np.maximum(CFG["CO_O_V_ABS"], CFG["CO_O_V_REL"] * v_e)
    hw = (eg.W + ac.W) / 2 + CFG["CO_OUT_MARGIN"]
    return dict(
        t=_times(frames, f0), left_label="lệch ngang khỏi đường đi ego (m, trái +)", right_label="TTC ego → Obstacle (s) / tốc độ (m/s)",
        series=[dict(name=f"d Actor {ev['actor_id']}", color="#dc2626", y=_r(d_a), axis="l"),
                dict(name=f"d Obstacle {ev['obstacle_id']}", color="#ca8a04", y=_r(d_o), axis="l", dash=True),
                dict(name="TTC ego → Obstacle", color="#16a34a", y=_r(np.clip(ttc, 0, 8)), axis="r"),
                dict(name="tốc độ ego", color="#2563eb", y=_r(v_e), axis="r", dash=True),
                dict(name="tốc độ Obstacle", color="#ca8a04", y=_r(v_o), axis="r", dash=True)],
        hlines=[dict(y=CFG["CO_IN_D"], axis="l", label=f"trong ±{CFG['CO_IN_D']}"), dict(y=-CFG["CO_IN_D"], axis="l", label=""),
                dict(y=hw, axis="l", label=f"ra ±{hw:.2f}"), dict(y=-hw, axis="l", label=""),
                dict(y=CFG["CO_TTC"], axis="r", label=f"{CFG['CO_TTC']} s")],
        flags=[dict(name="Actor trong đường đi ego, cùng hướng", color="#dc2626", on=inp.tolist()),
               dict(name="Actor ra khỏi đường đi", color="#9ca3af", on=out.tolist()),
               dict(name="Obstacle trong đường đi", color="#ca8a04", on=o_in.tolist()),
               dict(name="Obstacle chậm/đứng", color="#a16207", on=slow.tolist()),
               dict(name=f"TTC ≤ {CFG['CO_TTC']} s", color="#16a34a", on=(ttc <= CFG["CO_TTC"]).tolist())],
        note=(f"R58: ego (track {ev['other_id']}) chạy ≥ {CFG['CO_E_V_MIN']} m/s; đường đi ego = quỹ đạo thật nối thẳng "
              f"{CFG['CO_EXT']:.0f} m. Actor ở phía trước trong đường đi (|d| ≤ {CFG['CO_IN_D']} m, lệch hướng ≤ "
              f"{CFG['CO_ALIGN_DEG']:.0f}°) liên tục ≥ {CFG['CO_IN_MIN'] / 10} s, rồi trong {CFG['CO_EXIT_WITHIN'] / 10} s ra khỏi "
              f"(|d| ≥ nửa tổng rộng + {CFG['CO_OUT_MARGIN']} m) và dịch ngang ≥ {CFG['CO_MOVE']} m sau {CFG['CO_MOVE_AFTER'] / 10} s; "
              f"Actor không đi qua làn giao lộ lúc tách; ego giữ làn (cùng làn hoặc làn nối tiếp ≤ {CFG['CO_LANE_HOPS']} bước). "
              f"Obstacle: xe khác trong đường đi, phía trước chỗ Actor đứng, tốc độ ≤ max({CFG['CO_O_V_ABS']} m/s; "
              f"{CFG['CO_O_V_REL']}·v ego), TTC ego → Obstacle ≤ {CFG['CO_TTC']} s trong {CFG['CO_O_WINDOW'] / 10} s sau lúc Actor ra. "
              "TTC cắt ở 8 s."))


def evidence(trk, mp, ev, f0, f1):
    import detector_review as dr

    try:
        if ev["event_type"] == "oncoming_intrusion":
            return evidence_oncoming(trk, mp, ev, f0, f1)
        if ev["event_type"] == "cut_out":
            return evidence_cut_out(trk, mp, ev, f0, f1)
        return dr.evidence(trk, mp, ev, f0, f1)
    except Exception as exc:
        return dict(error=f"{type(exc).__name__}: {exc}")


# ---------------------------------------------------------------- payload một ca

def _pack(trk, tid, f0, f1, kind):
    d = series(trk, tid, f0, f1)
    if d.empty:
        return None
    return dict(track_id=str(tid), kind=kind, t=_times(d.index.values, f0), x=d.x.values.round(3).tolist(),
                y=d.y.values.round(3).tolist(), h=d.heading.values.round(4).tolist(), v=d.speed_rep.values.round(3).tolist())


def others_payload(trk, f0, f1, center, skip):
    out = []
    win = trk[(trk.timestep >= f0) & (trk.timestep <= f1)]
    for tid, g in win.groupby("track_id"):
        if str(tid) in skip:
            continue
        g = g.sort_values("timestep")
        if np.hypot(g.x.values - center[0], g.y.values - center[1]).min() > OTHERS_RADIUS:
            continue
        g = g.iloc[::2]
        out.append(dict(id=str(tid), type=str(g.object_type.iloc[0]), cat=int(g.category.iloc[0]),
                        t=_times(g.timestep.values, f0), x=g.x.values.round(2).tolist(), y=g.y.values.round(2).tolist(),
                        h=g.heading.values.round(3).tolist()))
    return out


def _span(trk, ids):
    fr = trk[trk.track_id.isin([i for i in ids if i is not None])].timestep
    return int(fr.min()), int(fr.max())


def _sim_payload(traj, off, kind):
    out = {}
    for name, e in traj["entities"].items():
        k = 4 if len(e["t"]) > 120 else 2     # quỹ đạo esmini 0,05 s: giữ 0,1–0,2 s
        k_ = kind if name == "Actor" else "pedestrian" if name.startswith("BgPed") else "car"
        out[name] = dict(kind=k_, t=[round(t + off, 2) for t in e["t"][::k]],
                         x=e["x"][::k], y=e["y"][::k], h=e["h"][::k], v=e["speed"][::k])
    return out


def _max_dev(sim, log):
    """lệch vị trí lớn nhất (m) giữa esmini và log cùng thời điểm, theo thực thể Ego/Actor/Obstacle"""
    res = {}
    for n in ("Ego", "Actor", "Obstacle"):
        a, b = sim.get(n), log.get(n)
        if not a or not b:
            continue
        t = np.asarray(a["t"])
        ok = (t >= b["t"][0]) & (t <= b["t"][-1])
        if not ok.any():
            continue
        bx, by = np.interp(t[ok], b["t"], b["x"]), np.interp(t[ok], b["t"], b["y"])
        res[n] = round(float(np.hypot(np.asarray(a["x"])[ok] - bx, np.asarray(a["y"])[ok] - by).max()), 2)
    return res


def simulate_c2(lg, trk, mp, work: Path):
    """Như `generate._generate_on_av2_map` nhưng trả kết quả thay vì nâng lỗi: (trạng thái, lý do, sim, làn .xodr)."""
    from scenariominer.pipeline_core.generate import simulate_file
    from scenariominer.pipeline_core.parameters import build_parameters, missing_for_xosc
    from scenariominer.pipeline_core.road_geometry import build_c2_scenario
    from scenariominer.pipeline_core.validators import validate_concrete, validate_ranges
    from scenariominer.pipeline_core.xodr_lanes import road_lanes
    from scenariominer.pipeline_core.xosc_gen import ROAD_FILE_NAME

    params = build_parameters(lg, GENERATOR_CFG)
    missing = missing_for_xosc(lg["event_type"], params)
    if missing:
        return "thieu_tham_so", "thiếu tham số: " + ", ".join(missing), None, None
    try:
        validate_ranges(params)
        validate_concrete(lg, straight_template=False)      # c2 bám vị trí ngang log, như generate_and_simulate
    except ValueError as exc:
        return "loi_tham_so", str(exc), None, None
    try:
        build_c2_scenario(lg, trk, mp, work, road_file=ROAD_FILE_NAME)
    except Exception as exc:
        return "r55_dung_loi", f"dựng c2 lỗi: {type(exc).__name__}: {exc}"[:300], None, None
    sim = simulate_file(work / "scenario.xosc", lg, ESMINI)
    try:
        lanes = [dict(poly=ln["polygon"], inter=ln["junction"] != "-1") for ln in road_lanes(work / ROAD_FILE_NAME)]
    except Exception:
        lanes = []
    if sim.sim_status != "passed" or sim.trajectory is None:
        return "r55_esmini_loi", (sim.failure_reason or "esmini không đạt")[:300], sim, lanes
    return "giu", None, sim, lanes


STATUS = {"giu": "giữ", "plaus": "loại: plausibility", "khong_logic": "loại: không trích được tham số",
          "thieu_tham_so": "giữ, không sinh .xosc (thiếu tham số)", "loi_tham_so": "giữ, không sinh .xosc (lỗi tham số)",
          "r55_dung_loi": "loại R55: dựng c2 lỗi", "r55_esmini_loi": "loại R55: esmini không đạt"}


def one_event(sid, j, ev, trk, mp, raw_map, origin, n_events):
    cid = f"{sid[:8]}-{j}"
    kind = ev["event_type"]
    flags = plausibility(ev, GENERATOR_CFG)
    lg, sim, lanes, reason, tags = None, None, [], None, []
    try:
        lg = extract_logical(dict(ev, event_id=f"{sid}-{j}", scenario_id=sid), trk, GENERATOR_CFG)
    except Exception as exc:
        reason = f"extract_logical: {type(exc).__name__}: {exc}"[:300]
    if flags:
        status = "plaus"
    elif lg is None:
        status = "khong_logic"
    else:
        work = Path(tempfile.mkdtemp(dir=TMP_DIR))
        try:
            status, reason, sim, lanes = simulate_c2(lg, trk, mp, work)
        finally:
            for p in work.iterdir():
                p.unlink()
            work.rmdir()
    if lg is not None:
        try:
            tags = geometry_tags(lg, trk, mp)
        except Exception:
            tags = []
    ids = [ev["actor_id"], ev.get("other_id"), ev.get("obstacle_id")]
    f0, f1 = _span(trk, ids)
    akind = "pedestrian" if kind == "pedestrian_crossing" else "car"
    log = {"Actor": _pack(trk, ev["actor_id"], f0, f1, akind)}
    if ev.get("other_id") is not None:
        log["Ego"] = _pack(trk, ev["other_id"], f0, f1, "car")
    if ev.get("obstacle_id") is not None:
        log["Obstacle"] = _pack(trk, ev["obstacle_id"], f0, f1, "car")
    log = {k: v for k, v in log.items() if v}
    center = np.array([log["Actor"]["x"][0], log["Actor"]["y"][0]])
    window = [round((lg["f0"] - f0) / 10, 2), round((lg["f1"] - f0) / 10, 2)] if lg else None
    sim_p, dev = None, {}
    if sim is not None and sim.trajectory is not None and lg is not None:
        sim_p = _sim_payload(sim.trajectory, window[0], akind)
        dev = _max_dev(sim_p, log)
    det = {k: _j(v) for k, v in ev.items() if k not in ("scenario_id", "event_id")}
    payload = dict(
        id=cid, scene_id=sid, event_type=kind, tags=tags, duration=(f1 - f0) / 10,
        ego_track=ev.get("other_id"), actor_track=str(ev["actor_id"]), obstacle_track=ev.get("obstacle_id"),
        window=window, event=[round((ev["t_start"] - f0) / 10, 2), round((ev["t_end"] - f0) / 10, 2)], frame0=f0,
        map=map_payload(raw_map, origin, center), road=dict(lane_polys=lanes),
        log=log, sim=sim_p, sim_ok=status == "giu", no_sim=None if sim_p else (reason or STATUS[status]),
        errors=reason or "", status=status, pipeline=STATUS[status], plausibility=flags, det_event=det,
        n_events_in_scene=n_events, n_same_kind_in_scene=None,
        metrics=dict(dev=dev, rmse_lon=_j(sim.rmse_longitudinal) if sim else None,
                     rmse_lat=_j(sim.rmse_lateral) if sim else None, min_ttc=_j(sim.min_ttc) if sim else None,
                     conflict=sim.conflict_level if sim else None),
        others=others_payload(trk, f0, f1, center, {str(i) for i in ids if i is not None}),
        evidence=evidence(trk, mp, ev, f0, f1))
    (OUT_SUB / f"{cid}.js").write_text(
        f"window.__case({json.dumps(cid)},{json.dumps(payload, separators=(',', ':'), allow_nan=False)});",
        encoding="utf-8")
    row = dict(id=cid, scene_id=sid, event_type=kind, status=status, tags=tags, near_edge=bool(ev.get("near_edge")),
               dev=max(dev.values()) if dev else None, conflict=payload["metrics"]["conflict"],
               ev={k: det.get(k) for k in KEY_FIELDS.get(kind, ()) + ("actor_id", "other_id", "t_start", "t_end", "duration")})
    return row


KEY_FIELDS = {
    "cut_in": ("gap_at_cut_in", "ttc_at_cut_in", "v_cutter", "v_follower", "side", "follower_is_ego"),
    "hard_braking": ("min_accel", "v_start", "v_end", "severity", "actor_is_ego"),
    "pedestrian_crossing": ("v_ped", "displacement", "in_crosswalk_ratio", "min_ttc"),
    "oncoming_intrusion": ("intrusion_depth", "intrusion_distance", "min_ttc", "v_actor", "v_other", "junction_distance"),
    "cut_out": ("obstacle_id", "min_ttc", "obstacle_gap", "v_ego", "v_obstacle", "lateral_move"),
}


def scan_scene(sid):
    try:
        sdir = DATA_DIR / sid
        df, m = detect.load_scenario(sdir)
        origin = detect.get_origin(df)
        sr = detect.process_scenario(sdir)
    except Exception as exc:
        return sid, [], f"{type(exc).__name__}: {exc}"[:200]
    rows = []
    for j, ev in enumerate(sr.events):
        try:
            rows.append(one_event(sid, j, ev, sr.trk, sr.mp, m, origin, len(sr.events)))
        except Exception as exc:
            traceback.print_exc()
            rows.append(dict(id=f"{sid[:8]}-{j}", scene_id=sid, event_type=ev["event_type"], status="loi_script",
                             error=f"{type(exc).__name__}: {exc}"[:300], tags=[], ev={}))
    return sid, rows, None


def _init():
    tempfile.tempdir = str(TMP_DIR)          # esmini ghi file tạm trên D:, không trên C:
    os.environ["TMP"] = os.environ["TEMP"] = str(TMP_DIR)


def main(procs=12, limit=None):
    from detector_viewer_all import write_html

    OUT_SUB.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    scenes = sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir())
    if limit:
        scenes = scenes[:limit]
    t0 = time.time()
    rows, errors = [], {}
    with Pool(procs, initializer=_init) as pool:
        for k, (sid, r, err) in enumerate(pool.imap_unordered(scan_scene, scenes, chunksize=4), 1):
            rows += r
            if err:
                errors[sid] = err
            if k % 200 == 0 or k == len(scenes):
                per = {}
                for x in rows:
                    per[x["event_type"]] = per.get(x["event_type"], 0) + 1
                print(f"{k}/{len(scenes)} scene, {len(rows)} event {per}, {time.time() - t0:.0f} s", flush=True)
    order = {t: i for i, t in enumerate(EVENT_TYPES)}
    rows.sort(key=lambda x: (order.get(x["event_type"], 9), x["scene_id"], int(x["id"].rsplit("-", 1)[1])))
    ids = [x["id"] for x in rows]
    assert len(ids) == len(set(ids)), "trùng mã ca (8 ký tự đầu scene)"
    info = dict(detector_version=DETECTOR_VERSION, scenes=len(scenes), scene_errors=len(errors),
                config=detect.config_snapshot(), seconds=round(time.time() - t0), data_dir=str(DATA_DIR),
                payload_dir=OUT_SUB.name, status=STATUS)
    INDEX_FILE.write_text(json.dumps(dict(info=info, rows=rows, scene_errors=errors), ensure_ascii=False), encoding="utf-8")
    write_html(HTML_FILE, rows, info)
    print("→", HTML_FILE, f"{len(rows)} event, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 12, int(sys.argv[2]) if len(sys.argv) > 2 else None)
