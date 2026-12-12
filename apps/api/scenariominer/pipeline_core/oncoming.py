"""Detector xe ngược chiều lấn làn (`oncoming_intrusion`, R57, detector 4.1.0).

Actor: xe đi tới, ở trong làn xe AV2 ngoài giao lộ mà mọi làn chứa nó đều ngược hướng chuyển động, tâm xe cách làn
đúng chiều gần nhất >= `OI_DEPTH`. Xe bị ảnh hưởng (ego): xe đối đầu phía trước trong hành lang của Actor, TTC <= `OI_TTC`.
"""
from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd


def _wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def _dist_polyline(p, c):
    """khoảng cách nhỏ nhất từ các điểm p (n, 2) tới polyline c (m, 2) và hướng đoạn gần nhất"""
    a, b = c[:-1], c[1:]
    ab = b - a
    l2 = np.maximum((ab ** 2).sum(1), 1e-9)
    tt = np.clip(((p[:, None, :] - a[None]) * ab[None]).sum(2) / l2[None], 0, 1)
    q = a[None] + tt[..., None] * ab[None]
    d = np.linalg.norm(p[:, None, :] - q, axis=2)
    j = d.argmin(1)
    return d[np.arange(len(p)), j], np.arctan2(ab[j, 1], ab[j, 0])


def _runs(mask, min_len, merge_gap=0):
    raw, start = [], None
    for i, b in enumerate(list(mask) + [False]):
        if b and start is None:
            start = i
        elif not b and start is not None:
            raw.append([start, i - 1])
            start = None
    merged = []
    for r in raw:
        if merged and r[0] - merged[-1][1] - 1 < merge_gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    return [(a, b) for a, b in merged if b - a + 1 >= min_len]


def _lanes(mp: Mapping, cfg: Mapping):
    road, inter = [], []
    for ln in mp["lanes"].values():
        if ln["type"] not in cfg["OI_LANE_TYPES"]:
            continue
        ring = np.vstack([ln["L"], ln["R"][::-1], ln["L"][:1]])
        (inter if ln["inter"] else road).append((ln, ring))
    return road, inter


def _near(items, xy, pad=30.0):
    lo, hi = xy.min(0) - pad, xy.max(0) + pad
    return [it for it in items if ((it[1] >= lo) & (it[1] <= hi)).all(1).any()]


def _frames(g: pd.DataFrame, road, inter, cfg: Mapping):
    """Mảng theo dòng của track g: ngược chiều?, hướng chuyển động, trong làn đúng chiều?, độ sâu, cách giao lộ."""
    xy = g[["x", "y"]].to_numpy(float)
    t = g.timestep.to_numpy(float) * cfg["DT"]
    n = len(g)
    road, inter = _near(road, xy), _near(inter, xy)
    vx, vy = np.gradient(xy[:, 0], t), np.gradient(xy[:, 1], t)
    mh = np.arctan2(vy, vx)
    moving = g.speed_pos.to_numpy(float) >= cfg["OI_V_MIN"]
    fwd = np.abs(_wrap(g.heading.to_numpy(float) - mh)) <= np.radians(cfg["OI_BODY_DEG"])
    has = np.zeros(n, bool)
    all_opp = np.ones(n, bool)
    own = np.zeros(n, bool)
    depth = np.full(n, np.inf)
    same_tol, opp_tol = np.radians(cfg["OI_SAME_DEG"]), np.radians(cfg["OI_OPP_DEG"])
    for ln, ring in road:
        inside = ln["poly"].contains_points(xy)
        _, ang = _dist_polyline(xy, ln["cl"])
        dang = np.abs(_wrap(mh - ang))
        same = dang <= same_tol
        if same.any():
            dr, _ = _dist_polyline(xy[same], ring)
            depth[same] = np.minimum(depth[same], np.where(inside[same], 0.0, dr))
        if inside.any():
            has |= inside
            all_opp &= ~inside | (dang >= opp_tol)
            own |= inside & same
    jdist = np.full(n, np.inf)
    for ln, ring in inter:
        dr, _ = _dist_polyline(xy, ring)
        jdist = np.minimum(jdist, np.where(ln["poly"].contains_points(xy), 0.0, dr))
    wrong = moving & fwd & has & all_opp
    return wrong, mh, own & moving, depth, jdist


def _affected(veh: pd.DataFrame, g: pd.DataFrame, s: int, e: int, mh, cfg: Mapping):
    """Xe đối đầu phía trước Actor có TTC nhỏ nhất (<= OI_TTC) trong [s, e + OI_POST]; None nếu không có."""
    dims = cfg["VEH_DIMS"]
    tid = g.track_id.iloc[0]
    fr = g.timestep.to_numpy()
    f_lo, f_hi = int(fr[s]), min(int(fr[e]) + cfg["OI_POST"], int(fr[-1]))
    la, wa = dims.get(g.object_type.iloc[0], dims["vehicle"])
    cand = veh[(veh.timestep >= f_lo) & (veh.timestep <= f_hi) & (veh.track_id != tid)
               & (veh.speed_pos >= cfg["OI_OTHER_V_MIN"])]
    if cand.empty:
        return None
    gi = pd.Series(np.arange(len(fr)), index=fr)
    idx = gi.reindex(cand.timestep.to_numpy()).to_numpy()
    ok = np.isfinite(idx)
    cand, idx = cand[ok], idx[ok].astype(int)
    ax, ay, ah = g.x.to_numpy(float)[idx], g.y.to_numpy(float)[idx], mh[idx]
    va = g.speed_pos.to_numpy(float)[idx]
    dx, dy = cand.x.to_numpy(float) - ax, cand.y.to_numpy(float) - ay
    c, sn = np.cos(ah), np.sin(ah)
    lon, lat = dx * c + dy * sn, -dx * sn + dy * c
    dh = np.abs(_wrap(cand.heading.to_numpy(float) - ah))
    lo = np.array([dims.get(t, dims["vehicle"])[0] for t in cand.object_type])
    wo = np.array([dims.get(t, dims["vehicle"])[1] for t in cand.object_type])
    gap = lon - (la + lo) / 2
    closing = va - cand.speed_pos.to_numpy(float) * np.cos(dh)
    hit = ((lon > 0) & (np.abs(lat) <= (wa + wo) / 2 + cfg["OI_CORR_MARGIN"])
           & (dh >= np.radians(cfg["OI_HEAD_ON_DEG"])) & (closing > 0.1))
    with np.errstate(invalid="ignore", divide="ignore"):
        ttc = np.where(hit, np.maximum(gap, 0.0) / np.maximum(closing, 0.1), np.inf)
    if not np.isfinite(ttc).any() or ttc.min() > cfg["OI_TTC"]:
        return None
    k = int(np.argmin(ttc))
    r = cand.iloc[k]
    return dict(other_id=str(r.track_id), min_ttc=float(ttc[k]), gap_at_min_ttc=float(gap[k]),
                v_actor=float(va[k]), v_other=float(r.speed_pos), f_min_ttc=int(r.timestep))


def detect_oncoming_intrusion(trk: pd.DataFrame, mp: Mapping, cfg: Mapping) -> list[dict]:
    veh = trk[trk.object_type.isin(cfg["VEH_TYPES"]) & (trk.category >= 1)]
    if veh.empty:
        return []
    road, inter = _lanes(mp, cfg)
    if not road:
        return []
    last, edge, dt = cfg["LAST_FRAME"], cfg["EDGE_FRAMES"], cfg["DT"]
    ctx = cfg["OI_CONTEXT"]
    ev = []
    for tid, g in veh.groupby("track_id"):
        if len(g) < 10:
            continue
        g = g.sort_values("timestep").reset_index(drop=True)
        wrong, mh, own, depth, jdist = _frames(g, road, inter, cfg)
        if not wrong.any():
            continue
        xy = g[["x", "y"]].to_numpy(float)
        for s, e in _runs(wrong, cfg["OI_MIN_FRAMES"], cfg["OI_MERGE_GAP"]):
            dist = float(np.hypot(*np.diff(xy[s:e + 1], axis=0).T).sum())
            if dist < cfg["OI_MIN_DIST"]:
                continue
            dseg = depth[s:e + 1]
            if not (np.isfinite(dseg).any() and dseg[np.isfinite(dseg)].max() >= cfg["OI_DEPTH"]):
                continue                                   # chỉ đè vạch / cắt cua
            jseg = jdist[s:e + 1]
            aff = _affected(veh, g, s, e, mh, cfg)
            if aff is None:
                continue
            t0, t1 = int(g.timestep.iloc[s]), int(g.timestep.iloc[e])
            ev.append(dict(
                event_type="oncoming_intrusion", actor_id=str(tid), other_id=aff["other_id"],
                t_start=t0, t_end=t1, duration=(t1 - t0 + 1) * dt,
                intrusion_depth=float(dseg[np.isfinite(dseg)].max()),
                intrusion_distance=dist, min_ttc=aff["min_ttc"], gap_at_min_ttc=aff["gap_at_min_ttc"],
                v_actor=aff["v_actor"], v_other=aff["v_other"],
                own_lane_before=bool(own[max(0, s - ctx):s].any()), own_lane_after=bool(own[e + 1:e + 1 + ctx].any()),
                junction_distance=float(jseg.min()) if np.isfinite(jseg).any() else None,
                actor_is_ego=str(tid) == "AV", other_is_ego=aff["other_id"] == "AV",
                near_edge=bool(t0 < edge or t1 > last - edge),
            ))
    return sorted(ev, key=lambda e: (e["t_start"], e["actor_id"]))
