"""Trang review detector: event do detector của pipeline (`detect.process_scenario`, 3.0.0) tìm ra trên scene ngẫu nhiên,
dựng lại bằng bản đồ AV2 → OpenDRIVE theo logic c2 (`method_c.build_case(full=True, fixed=True)`).

    python detector_review.py select [số ca mỗi loại = 20] [seed = 2026]   # chọn ca → cases_detector_review.json
    python detector_review.py build                                       # dựng + esmini → detector_review.html

Khác `select_holdout.py`: không lọc theo điều kiện của generator. Event nào detector trả ra cũng có thể được chọn,
kể cả event pipeline loại (`plausibility`), ego minh họa (log không có xe phù hợp; chỉ hiện log, không dựng
.xosc) và cut-in không đo được thời gian đổi làn. Mục đích là xem detector bắt đúng hay sai, không đo generator.
Scene ngẫu nhiên (seed cố định), không trùng scene của `cases.json` và `cases_holdout.json`, mỗi scene tối đa một ca.
"""
from __future__ import annotations

import json
import math
import random
import sys
import traceback

import numpy as np
from common import DATA_DIR, OUT_DIR, geometry_tags, load_cases, load_scene, logical_for, map_payload
from scenariominer.pipeline_core import detect
from scenariominer.pipeline_core.cutin_path import _project_many, _Track, _wrap
from scenariominer.pipeline_core.logical import GENERATOR_CFG, plausibility, series

KINDS = ("cut_in", "hard_braking", "pedestrian_crossing")
CFG = detect.DETECTOR_CFG


def _major():
    from scenariominer.pipeline_core import DETECTOR_VERSION
    return DETECTOR_VERSION.split(".")[0]


# bản 3.x giữ tên file cũ; từ 4.0.0 thêm hậu tố `_v4`... để trang review cũ vẫn mở được
_SFX = "" if _major() == "3" else f"_v{_major()}"
CASES_FILE = OUT_DIR / f"cases_detector_review{_SFX}.json"
OUT_SUB = OUT_DIR / f"detector_review{_SFX}"
HTML_FILE = OUT_DIR / f"detector_review{_SFX}.html"
OTHERS_RADIUS = 70.0


def _jsonable(v):
    if isinstance(v, (np.floating, float)):
        return None if not math.isfinite(float(v)) else round(float(v), 3)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


# ---------------------------------------------------------------- chọn ca

def select(per_kind: int = 20, seed: int = 2026):
    used = {c["scene_id"] for c in load_cases()}
    hold = OUT_DIR / "cases_holdout.json"
    if hold.exists():
        used |= {c["scene_id"] for c in json.loads(hold.read_text(encoding="utf-8"))}
    scenes = sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir() and p.name not in used)
    random.Random(seed).shuffle(scenes)
    picked = {k: [] for k in KINDS}
    n_scenes, counts = 0, {}
    for sid in scenes:
        if all(len(v) >= per_kind for v in picked.values()):
            break
        try:
            trk, mp, _, _, events = load_scene(sid)
        except Exception as exc:
            print("skip", sid, type(exc).__name__)
            continue
        n_scenes += 1
        for e in events:
            counts[e["event_type"]] = counts.get(e["event_type"], 0) + 1
        order = list(range(len(events)))
        random.Random(f"{seed}-{sid}").shuffle(order)
        for i in order:
            ev = events[i]
            kind = ev["event_type"]
            if len(picked[kind]) >= per_kind:
                continue
            flags = plausibility(ev, GENERATOR_CFG)
            try:
                lg = logical_for(ev, trk, sid, i)
                tags = geometry_tags(lg, trk, mp) if not lg["ego_synthetic"] else []
                ego_synth, lc_def = bool(lg["ego_synthetic"]), bool(lg.get("lc_duration_defaulted"))
            except Exception as exc:
                lg, tags, ego_synth, lc_def = None, [], None, None
                flags = flags + [f"extract_logical: {type(exc).__name__}"]
            picked[kind].append(dict(
                scene_id=sid, event_index=i, event_type=kind, tags=tags, t_start=ev["t_start"], t_end=ev["t_end"],
                actor_id=ev["actor_id"], other_id=ev.get("other_id"), n_events_in_scene=len(events),
                n_same_kind_in_scene=sum(e["event_type"] == kind for e in events),
                plausibility=flags, ego_synthetic=ego_synth, lc_duration_defaulted=lc_def,
                event={k: _jsonable(v) for k, v in ev.items() if k not in ("scenario_id",)}))
            break
        if n_scenes % 50 == 0:
            print(n_scenes, {k: len(v) for k, v in picked.items()})
    cases = [c for k in KINDS for c in picked[k]]
    CASES_FILE.write_text(json.dumps(dict(seed=seed, scenes_scanned=n_scenes, detector_version=_version(), counts=counts,
                                          cases=cases), indent=1, ensure_ascii=False), encoding="utf-8")
    print(len(cases), "cases from", n_scenes, "scenes ->", CASES_FILE, counts)


def _version():
    try:
        from scenariominer.pipeline_core import DETECTOR_VERSION
        return DETECTOR_VERSION
    except ImportError:
        return "3.0.0"


# ---------------------------------------------------------------- bằng chứng detector theo thời gian

def _times(frames, f0):
    return ((np.asarray(frames) - f0) / 10).round(2).tolist()


def _r(a, d=3):
    return [None if not np.isfinite(x) else round(float(x), d) for x in np.asarray(a, float)]


def _follower_series(trk, ev, frames):
    """khoảng hở / THW / TTC của xe sau (other_id) so với xe phanh, đo trên đường đã đi của xe phanh như detector"""
    d = series(trk, ev["actor_id"], 0, 10 ** 6)
    fol = series(trk, ev["other_id"], 0, 10 ** 6)
    xy = d[["x", "y"]].to_numpy(float)
    h0 = float(d.heading.iloc[0])
    path = np.vstack([xy[0] - CFG["BRAKE_FOLLOW_BACK"] * np.array([np.cos(h0), np.sin(h0)]), xy])
    scum = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
    fr = np.array([f for f in frames if f in d.index and f in fol.index])
    gap, thw, ttc, dd = (np.full(len(frames), np.nan) for _ in range(4))
    if len(fr):
        pos = np.searchsorted(d.index.values, fr)
        s_lead = scum[1 + pos]
        sf, dl, _ = _project_many(path, scum, fol.loc[fr, ["x", "y"]].to_numpy(float), s_lead - CFG["BRAKE_FOLLOW_BACK"],
                                  s_lead)
        dims = CFG["VEH_DIMS"]
        g = s_lead - sf - (dims.get(d.object_type.iloc[0], dims["vehicle"])[0]
                           + dims.get(fol.object_type.iloc[0], dims["vehicle"])[0]) / 2
        vf, vl = fol.loc[fr, "speed_rep"].to_numpy(float), d.loc[fr, "speed_rep"].to_numpy(float)
        k = np.searchsorted(frames, fr)
        gap[k], dd[k] = g, dl
        thw[k] = g / np.maximum(vf, 0.1)
        with np.errstate(divide="ignore", invalid="ignore"):
            ttc[k] = np.where(vf - vl > 0.1, g / (vf - vl), np.nan)
    return gap, thw, ttc, dd


def evidence_hard_braking(trk, ev, f0, f1):
    d = series(trk, ev["actor_id"], f0, f1)
    fr = d.index.values
    both = (d.accel_rep.values < CFG["BRAKE_THR"]) & (d.accel_pos.values < CFG["BRAKE_THR"])
    out = dict(
        t=_times(fr, f0), left_label="gia tốc (m/s²)", right_label="tốc độ (m/s) / THW, TTC xe sau (s)",
        series=[dict(name="accel_rep (từ vận tốc)", color="#dc2626", y=_r(d.accel_rep.values), axis="l"),
                dict(name="accel_pos (từ vị trí)", color="#f97316", y=_r(d.accel_pos.values), axis="l", dash=True),
                dict(name="tốc độ xe phanh", color="#dc2626", y=_r(d.speed_rep.values), axis="r", dash=True)],
        hlines=[dict(y=CFG["BRAKE_THR"], axis="l", label=f"ngưỡng {CFG['BRAKE_THR']}"),
                dict(y=CFG["ACC_MIN"], axis="l", label=f"vô lý {CFG['ACC_MIN']}"),
                dict(y=CFG["BRAKE_MIN_V0"], axis="r", label=f"v0 ≥ {CFG['BRAKE_MIN_V0']}")],
        flags=[dict(name="cả 2 kênh < ngưỡng", color="#dc2626", on=both.tolist()),
               dict(name="gia tốc vô lý (nhiễu)", color="#6b7280", on=d.accel_implausible.values.astype(bool).tolist())],
        note=(f"Điều kiện phanh: accel_rep và accel_pos cùng < {CFG['BRAKE_THR']} m/s² liên tục ≥ {CFG['BRAKE_MIN_FRAMES']} khung, "
              f"tốc độ 0,2 s trước lúc bắt đầu ≥ {CFG['BRAKE_MIN_V0']} m/s, không khung nào gia tốc ngoài "
              f"[{CFG['ACC_MIN']}, {CFG['ACC_MAX']}]."))
    if ev.get("other_id") and "BRAKE_FOLLOW_TTC" in CFG:
        fol = series(trk, ev["other_id"], f0, f1)
        vf = np.full(len(fr), np.nan)
        k = np.isin(fr, fol.index.values)
        vf[k] = fol.loc[fr[k], "speed_rep"].values
        gap, thw, ttc, dd = _follower_series(trk, ev, fr)
        lane = np.isfinite(dd) & (np.abs(dd) <= CFG["BRAKE_FOLLOW_LAT"])
        out["series"] += [dict(name=f"tốc độ xe sau {ev['other_id']}", color="#2563eb", y=_r(vf), axis="r", dash=True),
                          dict(name="THW xe sau", color="#2563eb", y=_r(np.clip(thw, 0, 8)), axis="r"),
                          dict(name="TTC xe sau", color="#16a34a", y=_r(np.clip(ttc, 0, 8)), axis="r")]
        out["hlines"].append(dict(y=CFG["BRAKE_FOLLOW_TTC"], axis="r", label="3 s"))
        out["flags"] += [dict(name="xe sau trên đường đã đi", color="#9ca3af", on=lane.tolist()),
                         dict(name="THW ≤ 3 s", color="#2563eb", on=(lane & (thw <= CFG["BRAKE_FOLLOW_THW"])).tolist()),
                         dict(name="TTC ≤ 3 s", color="#16a34a", on=(lane & (ttc <= CFG["BRAKE_FOLLOW_TTC"])).tolist())]
        out["note"] += (f" R54: phải có xe sau (ở đây track {ev['other_id']}) trên đường đã đi của xe phanh, lệch ≤ "
                        f"{CFG['BRAKE_FOLLOW_LAT']} m, khoảng hở ≤ {CFG['BRAKE_FOLLOW_MAX_GAP']:.0f} m, và từ lúc phanh tới 1 s sau "
                        f"khi hết phanh có TTC ≤ {CFG['BRAKE_FOLLOW_TTC']} s hoặc THW ≤ {CFG['BRAKE_FOLLOW_THW']} s. "
                        "THW/TTC cắt ở 8 s cho dễ xem.")
    else:
        out["note"] += " Detector 3.x không xét xe phía sau."
    return out


def evidence_ped(trk, mp, ev, f0, f1):
    if "PED_TTC" not in CFG:
        raise RuntimeError("detector 3.x: dùng bản review cũ")
    p = series(trk, ev["actor_id"], 0, 10 ** 6)
    vx, vy = detect._smooth_vel(p.reset_index(drop=True))
    p = p.assign(svx=vx, svy=vy).loc[f0:f1]
    v = series(trk, ev["other_id"], f0, f1)
    fr = np.array([f for f in p.index.values if f in v.index])
    n = len(p)
    k = np.searchsorted(p.index.values, fr)
    sp = p.speed_rep.to_numpy(float)
    ttc, lat_now, lat_at, ang, vv = (np.full(n, np.nan) for _ in range(5))
    dims = CFG["VEH_DIMS"]
    v_len, v_wid = dims.get(v.object_type.iloc[0], dims["vehicle"]) if len(v) else (4.6, 1.9)
    if len(fr):
        a, b = p.loc[fr], v.loc[fr]
        c, s_ = np.cos(b.heading.values), np.sin(b.heading.values)
        dx, dy = a.x.values - b.x.values, a.y.values - b.y.values
        lon, lat = dx * c + dy * s_, -dx * s_ + dy * c
        u, w = a.svx.values * c + a.svy.values * s_, -a.svx.values * s_ + a.svy.values * c
        gap = lon - v_len / 2 - CFG["PED_RADIUS"]
        clos = b.speed_rep.values - u
        with np.errstate(divide="ignore", invalid="ignore"):
            t = np.where((gap >= 0) & (clos > 0.1), np.maximum(gap, 0) / clos, np.nan)
        ttc[k], lat_now[k] = t, lat
        lat_at[k] = lat + w * np.nan_to_num(t)
        ang[k] = np.degrees(np.arctan2(np.abs(w), np.abs(u)))
        vv[k] = b.speed_rep.values
        mw = np.full(n, np.nan)
        mw[k] = np.abs(w) * CFG["PED_TIME_MARGIN"]
    else:
        mw = np.full(n, np.nan)
    hw = v_wid / 2 + CFG["PED_CORRIDOR_MARGIN"] + CFG["PED_RADIUS"]
    with np.errstate(invalid="ignore"):
        moving = (sp >= CFG["PED_MIN_SPEED"]) & (sp <= CFG["PED_MAX_SPEED"])
        car_moving = vv >= CFG["PED_VEH_V_MIN"]
        ttc_ok = ttc <= CFG["PED_TTC"]
        arrive = np.abs(lat_at) <= hw + mw
        cross = ang > CFG["PED_CROSS_ANGLE"]
    return dict(
        t=_times(p.index.values, f0), left_label="vị trí ngang so với tâm xe (m, trái +)", right_label="TTC (s)",
        series=[dict(name="ngang hiện tại", color="#7c3aed", y=_r(lat_now), axis="l"),
                dict(name="ngang lúc đầu xe tới (dự đoán)", color="#dc2626", y=_r(lat_at), axis="l", dash=True),
                dict(name=f"TTC tới xe {ev['other_id']}", color="#16a34a", y=_r(np.clip(ttc, 0, 8)), axis="r")],
        hlines=[dict(y=hw, axis="l", label=f"hành lang ±{hw:.2f}"), dict(y=-hw, axis="l", label=""),
                dict(y=CFG["PED_TTC"], axis="r", label=f"{CFG['PED_TTC']} s")],
        flags=[dict(name="người đi 0,5–3 m/s", color="#7c3aed", on=moving.tolist()),
               dict(name="xe chạy ≥ 2 m/s", color="#2563eb", on=car_moving.tolist()),
               dict(name="TTC ≤ 3 s", color="#16a34a", on=ttc_ok.tolist()),
               dict(name="lúc xe tới ở trong hành lang", color="#dc2626", on=arrive.tolist()),
               dict(name="băng ngang > 45°", color="#9ca3af", on=cross.tolist()),
               dict(name="⇒ xung đột", color="#111827", on=(moving & car_moving & ttc_ok & arrive & cross).tolist())],
        note=(f"R54: người đi bộ đi {CFG['PED_MIN_SPEED']}–{CFG['PED_MAX_SPEED']} m/s ở phía trước đầu xe {ev['other_id']} "
              f"(xe chạy ≥ {CFG['PED_VEH_V_MIN']} m/s), TTC = khoảng hở đầu xe / tốc độ tiếp cận ≤ {CFG['PED_TTC']} s, lúc đầu "
              f"xe tới thì vị trí ngang dự đoán (đi thẳng vận tốc hiện tại) nằm trong hành lang ±{hw:.2f} m (bề rộng xe + "
              f"{CFG['PED_CORRIDOR_MARGIN']} m mỗi bên + bán kính người), nới thêm quãng đi trong {CFG['PED_TIME_MARGIN']} s; "
              f"hướng đi lệch hướng xe > {CFG['PED_CROSS_ANGLE']:.0f}°; liên tục ≥ {CFG['PED_CONFLICT_MIN_FRAMES'] / 10} s. "
              "Không xét vạch qua đường hay làn. TTC cắt ở 8 s cho dễ xem."))


def evidence_cut_in(trk, ev, f0, f1):
    """Tái tính s/d của xe chen theo toàn bộ đường đi xe bị chen (detector dùng đoạn quanh lúc tiếp cận, nên số có
    thể lệch nhẹ ở hai đầu)."""
    veh = trk[trk.object_type.isin(CFG["VEH_TYPES"])]
    g_s = veh[veh.track_id == ev["other_id"]]
    g_o = veh[veh.track_id == ev["actor_id"]]
    sub = _Track(g_s, CFG["VEH_DIMS"][g_s.object_type.iloc[0]])
    cut = _Track(g_o, CFG["VEH_DIMS"][g_o.object_type.iloc[0]])
    path = sub.xy.copy()
    yl = sub.yaw[-1]
    path = np.vstack([path, path[-1] + CFG["CI_EXT"] * np.array([np.cos(yl), np.sin(yl)])])
    scum = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
    frames = np.arange(f0, f1 + 1)
    i_s, i_o = sub.idx(frames), cut.idx(frames)
    have = (i_s >= 0) & (i_o >= 0)
    hw, half_len = (sub.W + cut.W) / 2, (sub.L + cut.L) / 2
    d_in = hw - min(sub.W, cut.W) * CFG["CI_IN_FRAC"]
    dd, gap, ang, thw = (np.full(len(frames), np.nan) for _ in range(4))
    if have.any():
        fr = frames[have]
        ss = scum[fr - sub.f0]
        sc, d, tang = _project_many(path, scum, cut.xy[i_o[have]], ss - 15.0, ss + 70.0)
        dd[have] = d
        gap[have] = sc - ss - half_len
        ang[have] = np.degrees(np.abs(_wrap(cut.yaw[i_o[have]] - tang)))
        thw[have] = gap[have] / np.maximum(sub.v[i_s[have]], 0.1)
    with np.errstate(invalid="ignore"):
        inside = np.isfinite(dd) & (np.abs(dd) <= d_in) & (gap >= 0)
        out = np.isfinite(dd) & (np.abs(dd) >= hw + CFG["CI_OUT_M"])
        aligned = inside & (ang <= CFG["CI_ALIGN_DEG"])
        thw_ok = np.isfinite(thw) & (thw <= CFG["CI_THW"]) & (gap >= 0)
    return dict(
        t=_times(frames, f0), left_label="lệch ngang d khỏi đường đi xe bị chen (m, trái +)", right_label="khoảng hở dọc (m)",
        series=[dict(name="d xe chen", color="#dc2626", y=_r(dd), axis="l"),
                dict(name="khoảng hở (đuôi–đầu)", color="#2563eb", y=_r(gap), axis="r", dash=True)],
        hlines=[dict(y=d_in, axis="l", label=f"vào ±{d_in:.2f}"), dict(y=-d_in, axis="l", label=""),
                dict(y=hw + CFG["CI_OUT_M"], axis="l", label=f"ngoài ±{hw + CFG['CI_OUT_M']:.2f}"),
                dict(y=-(hw + CFG["CI_OUT_M"]), axis="l", label=""), dict(y=0, axis="r", label="hở 0")],
        flags=[dict(name="ngoài đường đi", color="#9ca3af", on=out.tolist()),
               dict(name="trong đường đi, phía trước", color="#dc2626", on=inside.tolist()),
               dict(name=f"… và lệch hướng ≤ {CFG['CI_ALIGN_DEG']:.0f}°", color="#16a34a", on=aligned.tolist()),
               dict(name=f"THW ≤ {CFG['CI_THW']} s", color="#2563eb", on=thw_ok.tolist())],
        note=(f"Xe bị chen = track {ev['other_id']}{' (AV)' if ev['other_id'] == 'AV' else ''} = Ego. Đường đi = quỹ đạo thật "
              f"của xe bị chen nối thẳng {CFG['CI_EXT']:.0f} m. Điều kiện: trong {CFG['CI_LOOKBACK'] / 10:.0f} s trước, xe chen "
              f"ở ngoài (|d| ≥ {hw + CFG['CI_OUT_M']:.2f} m) rồi vào (|d| ≤ {d_in:.2f} m, phía trước), dịch ngang ≥ "
              f"max({CFG['CI_MOVE']} m; {CFG['CI_MOVE_FRAC']}·hw), THW lúc vào ≤ {CFG['CI_THW']} s, sau đó ở trong, cùng hướng "
              f"(≤ {CFG['CI_ALIGN_DEG']:.0f}°) ≥ {CFG['CI_AFTER'] / 10:.0f} s trong {CFG['CI_POST'] / 10:.0f} s; xe bị chen giữ quỹ đạo "
              f"(lệch cung tròn ≤ {CFG['CI_SUBJ_DEV']} m), không rẽ hơn xe chen quá {CFG['CI_TURN_MARGIN_DEG']:.0f}°, không tự dịch "
              f"về phía xe chen > {CFG['CI_SUBJ_TOW']} m. Không dùng làn bản đồ. Đường cong ở đây tái tính trên cả quỹ đạo "
              "xe bị chen nên có thể lệch nhẹ so với số detector dùng."
              + (f" R54: xe chen phải đổi làn bản đồ (làn sau khi vào không nối tiếp từ làn lúc tiếp cận); event ghi "
                 f"cutter_lane_change = {ev.get('cutter_lane_change')} (null: không xác định được làn, giữ như R43)."
                 if "CI_LANE_HOPS" in CFG else "")))


def evidence(trk, mp, ev, f0, f1):
    try:
        if ev["event_type"] == "hard_braking":
            return evidence_hard_braking(trk, ev, f0, f1)
        if ev["event_type"] == "pedestrian_crossing":
            return evidence_ped(trk, mp, ev, f0, f1)
        return evidence_cut_in(trk, ev, f0, f1)
    except Exception as exc:
        return dict(error=f"{type(exc).__name__}: {exc}")


# ---------------------------------------------------------------- mọi đối tượng khác quanh sự kiện (chỉ panel log)

def others_payload(trk, f0, f1, center, skip: set[str]):
    out = []
    win = trk[(trk.timestep >= f0) & (trk.timestep <= f1)]
    for tid, g in win.groupby("track_id"):
        if tid in skip:
            continue
        g = g.sort_values("timestep")
        if np.hypot(g.x.values - center[0], g.y.values - center[1]).min() > OTHERS_RADIUS:
            continue
        g = g.iloc[::2]
        out.append(dict(id=str(tid), type=str(g.object_type.iloc[0]), cat=int(g.category.iloc[0]),
                        t=_times(g.timestep.values, f0), x=g.x.values.round(2).tolist(), y=g.y.values.round(2).tolist(),
                        h=g.heading.values.round(3).tolist()))
    return out


def _pack(trk, tid, f0, f1, kind):
    d = series(trk, tid, f0, f1)
    return dict(track_id=str(tid), kind=kind, t=_times(d.index.values, f0), x=d.x.values.round(3).tolist(),
                y=d.y.values.round(3).tolist(), h=d.heading.values.round(4).tolist(), v=d.speed_rep.values.round(3).tolist())


def log_only_payload(case, trk, raw_map, origin, why: str):
    """Ego minh họa hoặc dựng lỗi: chỉ hiện log (Actor + đối tượng quanh), không có .xosc."""
    a = series(trk, case["actor_id"], 0, 10 ** 6)
    f0, f1 = int(a.index.min()), int(a.index.max())
    kind = "pedestrian" if case["event_type"] == "pedestrian_crossing" else "car"
    log = {"Actor": _pack(trk, case["actor_id"], f0, f1, kind)}
    if case.get("other_id"):
        log["Ego"] = _pack(trk, case["other_id"], f0, f1, "car")
    c = np.array([log["Actor"]["x"][0], log["Actor"]["y"][0]])
    return dict(id=f"{case['scene_id'][:8]}-{case['event_index']}", scene_id=case["scene_id"], event_type=case["event_type"],
                tags=case["tags"], duration=(f1 - f0) / 10, t_event=(case["t_start"] - f0) / 10,
                ego_track=case.get("other_id"), actor_track=case["actor_id"], window=None,
                event=[round((case["t_start"] - f0) / 10, 2), round((case["t_end"] - f0) / 10, 2)],
                map=map_payload(raw_map, origin, c), road=dict(lane_polys=[]), road_label=why,
                placement={}, log=log, sim=None, metrics=None, sim_ok=False, errors="", no_sim=why), f0, f1


def build():
    from detector_viewer import write_html
    from method_c import build_case

    meta = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    payloads = []
    for case in meta["cases"]:
        cid = f"{case['scene_id'][:8]}-{case['event_index']}"
        out = OUT_SUB / cid
        out.mkdir(parents=True, exist_ok=True)
        trk, mp, raw_map, origin, events = load_scene(case["scene_id"])
        ev = events[case["event_index"]]
        assert ev["event_type"] == case["event_type"] and str(ev["actor_id"]) == str(case["actor_id"]), cid
        p = None
        if case["ego_synthetic"] is False:
            try:
                p = build_case(case, out, full=True, fixed=True)
                f0 = int(round(case["t_start"] - p["event"][0] * 10))
                f1 = f0 + int(round(p["duration"] * 10))
            except Exception as exc:
                traceback.print_exc()
                p, f0, f1 = log_only_payload(case, trk, raw_map, origin, f"dựng .xosc lỗi: {type(exc).__name__}: {exc}")
        else:
            why = ("ego minh họa: log không có xe phù hợp làm Ego, pipeline dùng ego tổng hợp trên đường thẳng"
                   if case["ego_synthetic"] else "không trích được tham số logic")
            p, f0, f1 = log_only_payload(case, trk, raw_map, origin, why)
        skip = {v["track_id"] for v in p["log"].values()}
        center = np.array([p["log"]["Actor"]["x"][0], p["log"]["Actor"]["y"][0]])
        p.update(others=others_payload(trk, f0, f1, center, skip), evidence=evidence(trk, mp, ev, f0, f1),
                 det_event=case["event"], plausibility=case["plausibility"], ego_synthetic=case["ego_synthetic"],
                 lc_duration_defaulted=case["lc_duration_defaulted"], n_events_in_scene=case["n_events_in_scene"],
                 n_same_kind_in_scene=case["n_same_kind_in_scene"],
                 pipeline=("loại (plausibility: " + ", ".join(case["plausibility"]) + ")") if case["plausibility"]
                 else "giữ, ego minh họa" if case["ego_synthetic"] else "giữ")
        m = p.get("metrics") or {}
        print(cid, p["event_type"], p["pipeline"], "sim_ok", p["sim_ok"], "max_rel_dev",
              (m.get("max_rel_dev") or {}).get("d"), p.get("no_sim", "")[:80])
        (out / "payload.json").write_text(json.dumps(p), encoding="utf-8")
        payloads.append(p)
    info = dict(seed=meta["seed"], scenes_scanned=meta["scenes_scanned"], detector_version=meta["detector_version"],
                config=detect.config_snapshot(), counts=meta.get("counts"))
    write_html(HTML_FILE, payloads, info)
    print("→", HTML_FILE)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "select":
        select(*(int(a) for a in sys.argv[2:4]))
    else:
        build()
