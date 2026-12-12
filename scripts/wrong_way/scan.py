"""Prototype quét xe đi ngược chiều trên AV2 (chưa nối pipeline, chỉ để kiểm logic).

python scan.py <AV2 val dir> <out.csv> [--max N] [--workers K]

Bước 1 (ứng viên): xe đi tới (thân xe cùng hướng chuyển động), tốc độ >= V_MIN, nằm trong ít nhất một làn
xe không thuộc giao lộ, và mọi làn như vậy chứa nó đều ngược hướng chuyển động >= OPP_DEG; liên tục >= MIN_FRAMES
và đi >= MIN_DIST.
Bước 2 (xe bị ảnh hưởng, như R54): xe khác phía trước, trong hành lang của xe ngược chiều, hướng đối đầu,
TTC = khoảng hở / tốc độ tiếp cận <= TTC.
"""
from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps" / "api"))
from scenariominer.pipeline_core import detect as D  # noqa: E402

CFG = dict(
    V_MIN=3.0,          # m/s
    BODY_DEG=45.0,      # |heading - hướng chuyển động| <= 45 => đi tới, không lùi
    OPP_DEG=135.0,      # làn ngược hướng chuyển động >= 135
    MIN_FRAMES=10,      # 1 s
    MERGE_GAP=3,
    MIN_DIST=10.0,      # m
    LANE_TYPES=("VEHICLE", "BUS"),
    # bước 2
    HEAD_ON_DEG=150.0,  # hướng xe kia lệch >= 150 so với xe ngược chiều
    CORR_MARGIN=0.5,    # m, hành lang = nửa tổng bề rộng + 0,5
    TTC=3.0,            # s
    TTC_LOOSE=5.0,      # s, chỉ để đếm
    POST=10,            # frame xét thêm sau đoạn ngược chiều
)


def lane_dirs(mp):
    """Làn xe ngoài giao lộ (để xét chiều) và làn giao lộ (để đo khoảng cách tới giao lộ)."""
    road, inter = [], []
    for lid, ln in mp["lanes"].items():
        if ln["type"] not in CFG["LANE_TYPES"]:
            continue
        ring = np.vstack([ln["L"], ln["R"][::-1], ln["L"][:1]])
        item = (lid, ln, ring)
        (inter if ln["inter"] else road).append(item)
    return road, inter


def _near(items, xy, pad=30.0):
    lo, hi = xy.min(0) - pad, xy.max(0) + pad
    return [it for it in items if ((it[2] >= lo) & (it[2] <= hi)).all(1).any()]


def wrong_frames(g, lanes):
    """Mỗi frame: ngược chiều?, hướng chuyển động, trong làn đúng chiều?, độ sâu vào làn ngược (m), cách giao lộ (m)."""
    road, inter = lanes
    xy = g[["x", "y"]].to_numpy(float)
    t = g.timestep.to_numpy(float) * 0.1
    n = len(g)
    if n < 5:
        z = np.zeros(n)
        return z.astype(bool), z, z.astype(bool), z, z
    road, inter = _near(road, xy), _near(inter, xy)
    vx, vy = np.gradient(xy[:, 0], t), np.gradient(xy[:, 1], t)
    mh = np.arctan2(vy, vx)
    sp = g.speed_pos.to_numpy(float)
    fwd = np.abs(D.wrap(g.heading.to_numpy(float) - mh)) <= np.radians(CFG["BODY_DEG"])
    moving = sp >= CFG["V_MIN"]
    has = np.zeros(n, bool)
    all_opp = np.ones(n, bool)
    own = np.zeros(n, bool)
    depth = np.full(n, np.inf)   # khoảng cách tới làn đúng chiều (|dang| <= 45) gần nhất
    for _lid, ln, ring in road:
        inside = ln["poly"].contains_points(xy)
        _, ang_all = D.dist_to_polyline(xy, ln["cl"])
        same = np.abs(D.wrap(mh - ang_all)) <= np.radians(45)
        if same.any():
            dr, _ = D.dist_to_polyline(xy[same], ring)
            dr = np.where(inside[same], 0.0, dr)
            depth[same] = np.minimum(depth[same], dr)
        if not inside.any():
            continue
        idx = np.where(inside)[0]
        dang = np.abs(D.wrap(mh[idx] - ang_all[idx]))
        has[idx] = True
        all_opp[idx] &= dang >= np.radians(CFG["OPP_DEG"])
        own[idx] |= dang <= np.radians(45)
    jdist = np.full(n, np.inf)
    for _lid, ln, ring in inter:
        dr, _ = D.dist_to_polyline(xy, ring)
        dr = np.where(ln["poly"].contains_points(xy), 0.0, dr)
        jdist = np.minimum(jdist, dr)
    return moving & fwd & has & all_opp, mh, own & moving, depth, jdist


def affected(trk, g, s, e, mh, dims):
    tid = g.track_id.iloc[0]
    fr = g.timestep.to_numpy()
    f_lo, f_hi = int(fr[s]), min(int(fr[e]) + CFG["POST"], int(fr[-1]))
    L_a, W_a = dims.get(g.object_type.iloc[0], dims["vehicle"])
    cand = trk[(trk.timestep >= f_lo) & (trk.timestep <= f_hi) & trk.object_type.isin(D.DETECTOR_CFG["VEH_TYPES"])
               & (trk.track_id != tid)]
    best = None
    gi = {int(f): i for i, f in enumerate(fr)}
    for oid, o in cand.groupby("track_id"):
        L_o, W_o = dims.get(o.object_type.iloc[0], dims["vehicle"])
        ttc_min, gap_at = np.inf, None
        for r in o.itertuples():
            i = gi.get(int(r.timestep))
            if i is None:
                continue
            ax, ay, h = g.x.iloc[i], g.y.iloc[i], mh[i]
            lon, lat = D.rel_frame(ax, ay, h, r.x, r.y)
            if lon <= 0 or abs(lat) > (W_a + W_o) / 2 + CFG["CORR_MARGIN"]:
                continue
            dh = abs(D.wrap(r.heading - h))
            if dh < np.radians(CFG["HEAD_ON_DEG"]):
                continue
            gap = lon - (L_a + L_o) / 2
            closing = g.speed_pos.iloc[i] - r.speed_pos * np.cos(dh)
            if closing <= 0.1:
                continue
            ttc = max(gap, 0.0) / closing
            if ttc < ttc_min:
                ttc_min, gap_at = ttc, (float(gap), float(r.speed_pos), int(r.timestep))
        if ttc_min <= CFG["TTC_LOOSE"] and (best is None or ttc_min < best[1]):
            best = (str(oid), float(ttc_min), gap_at, bool(oid == "AV"))
    return best


def scan_scene(sdir: Path):
    try:
        df, m = D.load_scenario(sdir)
    except D.SceneReadError:
        return []
    origin = D.get_origin(df)
    trk = D.preprocess_tracks(df, origin)
    trk["track_id"] = trk.track_id.astype(str)
    mp = D.build_map(m, origin)
    lanes = lane_dirs(mp)
    dims = D.DETECTOR_CFG["VEH_DIMS"]
    rows = []
    for tid, g in trk.groupby("track_id"):
        if g.object_type.iloc[0] not in D.DETECTOR_CFG["VEH_TYPES"]:
            continue
        g = g.sort_values("timestep").reset_index(drop=True)
        wf, mh, own, depth, jdist = wrong_frames(g, lanes)
        if not wf.any():
            continue
        for s, e in D.runs(wf, CFG["MIN_FRAMES"], CFG["MERGE_GAP"]):
            xy = g[["x", "y"]].to_numpy(float)[s:e + 1]
            dist = float(np.hypot(*np.diff(xy, axis=0).T).sum())
            if dist < CFG["MIN_DIST"]:
                continue
            aff = affected(trk, g, s, e, mh, dims)
            rows.append(dict(
                scenario_id=sdir.name, track_id=tid, object_type=g.object_type.iloc[0],
                category=int(g.category.iloc[0]), is_av=tid == "AV",
                f0=int(g.timestep.iloc[s]), f1=int(g.timestep.iloc[e]), dur_s=round((e - s + 1) * 0.1, 1),
                dist_m=round(dist, 1), v_mean=round(float(g.speed_pos.iloc[s:e + 1].mean()), 2),
                near_edge=D.near_edge(int(g.timestep.iloc[s]), int(g.timestep.iloc[e])),
                depth_max=round(float(np.nanmax(np.where(np.isfinite(depth[s:e + 1]), depth[s:e + 1], np.nan)))
                                if np.isfinite(depth[s:e + 1]).any() else -1, 2),
                junction_min=round(float(jdist[s:e + 1].min()), 1) if np.isfinite(jdist[s:e + 1]).any() else -1,
                own_before=bool(own[max(0, s - 30):s].any()), own_after=bool(own[e + 1:e + 31].any()),
                other_id=aff[0] if aff else "", other_is_av=aff[3] if aff else "",
                min_ttc=round(aff[1], 2) if aff else "",
                gap_m=round(aff[2][0], 1) if aff else "", other_v=round(aff[2][1], 2) if aff else "",
            ))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("out")
    ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    dirs = sorted(p for p in Path(a.root).iterdir() if p.is_dir())
    if a.max:
        dirs = dirs[:a.max]
    rows = []
    with ProcessPoolExecutor(a.workers) as ex:
        for i, r in enumerate(ex.map(scan_scene, dirs, chunksize=8)):
            rows += r
            if (i + 1) % 500 == 0:
                print(f"{i + 1}/{len(dirs)} scenes, {len(rows)} candidates", flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    keys = list(rows[0].keys()) if rows else ["scenario_id"]
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(rows)
    print(f"done: {len(dirs)} scenes, {len(rows)} candidates -> {a.out}")


if __name__ == "__main__":
    main()
