"""Detector cut-out (`cut_out`, R58, detector 4.1.0; R60, 4.2.0: Obstacle trên hướng chạy lúc đó của ego).

Xe trước (Actor) chạy trên đường đi của ego rồi đổi làn tách ra, làm lộ xe đứng yên / chạy chậm (Obstacle) phía
trước ego; ego giữ làn. Đường đi của ego = quỹ đạo thật nối thẳng `CO_EXT` m theo hướng cuối (như R43).
"""
from __future__ import annotations

from collections.abc import Callable, Mapping

import numpy as np
import pandas as pd

from .cutin_path import _follows, _project_many

NF = 110


def _wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def _runs(mask, min_len):
    out, start = [], None
    for i, b in enumerate(list(mask) + [False]):
        if b and start is None:
            start = i
        elif not b and start is not None:
            if i - start >= min_len:
                out.append((start, i - 1))
            start = None
    return out


class _Tr:
    """mảng theo frame 0..LAST_FRAME (NaN nếu không có)."""

    def __init__(self, g: pd.DataFrame, cfg: Mapping):
        dims = cfg["VEH_DIMS"]
        n = cfg["LAST_FRAME"] + 1
        self.id = str(g.track_id.iloc[0])
        self.L, self.W = dims.get(g.object_type.iloc[0], dims["vehicle"])
        f = g.timestep.to_numpy(int)
        self.X, self.Y, self.V, self.H, self.B = (np.full(n, np.nan) for _ in range(5))
        x, y = g.x.to_numpy(float), g.y.to_numpy(float)
        self.X[f], self.Y[f] = x, y
        self.V[f] = g.speed_pos.to_numpy(float)
        self.B[f] = g.heading.to_numpy(float)
        if len(f) >= 3:
            t = f * cfg["DT"]
            self.H[f] = np.arctan2(np.gradient(y, t), np.gradient(x, t))
        self.H[~(self.V >= 1.0)] = np.nan
        self.ok = np.isfinite(self.X)

    def xy(self):
        idx = np.where(self.ok)[0]
        return np.c_[self.X[idx], self.Y[idx]], idx


def detect_cut_out(trk: pd.DataFrame, mp: Mapping, cfg: Mapping,
                   lane_fn: Callable | None = None, lane_graph: Mapping | None = None) -> list[dict]:
    """`lane_fn(xy, heading)` -> làn bản đồ mỗi điểm (như `assign_lanes`); `lane_graph` -> successors."""
    veh = trk[trk.object_type.isin(cfg["VEH_TYPES"]) & (trk.category >= 1)]
    if veh.empty:
        return []
    n = cfg["LAST_FRAME"] + 1
    tracks = {}
    for tid, g in veh.groupby("track_id"):
        if len(g) >= 10:
            tracks[str(tid)] = _Tr(g.sort_values("timestep"), cfg)
    inter = [ln["poly"] for ln in mp["lanes"].values() if ln["inter"]]
    last, edge, dt = cfg["LAST_FRAME"], cfg["EDGE_FRAMES"], cfg["DT"]
    ev = []
    for eg in tracks.values():
        exy, ei = eg.xy()
        if len(ei) < 20 or not np.nanmax(eg.V) >= cfg["CO_E_V_MIN"]:
            continue
        hl = eg.H[ei[-1]] if np.isfinite(eg.H[ei[-1]]) else eg.B[ei[-1]]
        path = np.vstack([exy, exy[-1] + cfg["CO_EXT"] * np.array([np.cos(hl), np.sin(hl)])])
        scum = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
        s_ego = np.full(n, np.nan)
        s_ego[ei] = scum[:len(ei)]
        proj = []
        for ob in tracks.values():
            if ob.id == eg.id:
                continue
            both = np.where(eg.ok & ob.ok)[0]
            if len(both) < 10:
                continue
            s, d, tang = _project_many(path, scum, np.c_[ob.X[both], ob.Y[both]], s_ego[both] - 5, s_ego[both] + cfg["CO_LOOK"])
            lon, dd, ang = (np.full(n, np.nan) for _ in range(3))
            lon[both], dd[both] = s - s_ego[both], d
            ang[both] = np.abs(_wrap(ob.H[both] - tang))
            proj.append((ob, lon, dd, ang))
        for ac, lon_a, d_a, ang_a in proj:
            with np.errstate(invalid="ignore"):
                inp = (lon_a > 0) & (np.abs(d_a) <= cfg["CO_IN_D"]) & (ang_a <= np.radians(cfg["CO_ALIGN_DEG"]))
                out = np.abs(d_a) >= (eg.W + ac.W) / 2 + cfg["CO_OUT_MARGIN"]
            for s0, e0 in _runs(inp, cfg["CO_IN_MIN"]):
                xs = [f for f in range(e0 + 1, min(n, e0 + 1 + cfg["CO_EXIT_WITHIN"])) if out[f]]
                if not xs:
                    continue
                x = xs[0]
                x5 = min(x + cfg["CO_MOVE_AFTER"], n - 1)
                if not (np.isfinite(d_a[x5]) and abs(d_a[x5] - d_a[e0]) >= cfg["CO_MOVE"]):
                    continue
                if not eg.V[x] >= cfg["CO_E_V_MIN"]:
                    continue
                # Actor tách bằng đổi làn, không rẽ khỏi đường ở giao lộ
                seg = np.arange(e0, x5 + 1)
                seg = seg[ac.ok[seg]]
                lxy = np.c_[ac.X[seg], ac.Y[seg]]
                if any(p.contains_points(lxy).any() for p in inter):
                    continue
                # ego giữ làn
                f2 = min(x + 10, n - 1)
                if lane_fn is not None and lane_graph is not None:
                    if not (eg.ok[e0] and eg.ok[f2]):
                        continue
                    ln = lane_fn(np.array([[eg.X[e0], eg.Y[e0]], [eg.X[f2], eg.Y[f2]]]), np.array([eg.B[e0], eg.B[f2]]))
                    if ln[0] is None or ln[1] is None or not (
                            ln[0] == ln[1] or _follows(ln[0], ln[1], lane_graph, cfg["CO_LANE_HOPS"])):
                        continue
                best = None
                for ob, lon_o, d_o, _ in proj:
                    if ob.id == ac.id:
                        continue
                    for f in range(x, min(n, x + cfg["CO_O_WINDOW"] + 1)):
                        if not (np.isfinite(lon_o[f]) and np.isfinite(lon_a[e0]) and np.isfinite(eg.V[f])):
                            continue
                        if abs(d_o[f]) > cfg["CO_IN_D"] or lon_o[f] <= lon_a[e0]:
                            continue
                        # R60: Obstacle trên hướng chạy lúc đó của ego, không chỉ trên quỹ đạo về sau (ego sắp rẽ)
                        h = eg.H[f] if np.isfinite(eg.H[f]) else eg.B[f]
                        ox, oy = ob.X[f] - eg.X[f], ob.Y[f] - eg.Y[f]
                        o_lon, o_lat = ox * np.cos(h) + oy * np.sin(h), -ox * np.sin(h) + oy * np.cos(h)
                        if not (o_lon > 0 and abs(o_lat) <= (eg.W + ob.W) / 2 + cfg["CO_O_HEAD_MARGIN"]):
                            continue
                        v_o = ob.V[f]
                        if not v_o <= max(cfg["CO_O_V_ABS"], cfg["CO_O_V_REL"] * eg.V[f]):
                            continue
                        gap = lon_o[f] - (eg.L + ob.L) / 2
                        clos = eg.V[f] - v_o
                        if clos <= 0.1:
                            continue
                        ttc = max(gap, 0.0) / clos
                        if ttc <= cfg["CO_TTC"] and (best is None or ttc < best["min_ttc"]):
                            best = dict(obstacle_id=ob.id, min_ttc=float(ttc), obstacle_gap=float(gap),
                                        v_obstacle=float(v_o), v_ego=float(eg.V[f]), f=int(f), obstacle_lat=float(o_lat))
                if best is None:
                    continue
                t0, t1 = int(e0), max(int(best["f"]), int(e0) + 1)
                ev.append(dict(
                    event_type="cut_out", actor_id=ac.id, other_id=eg.id, obstacle_id=best["obstacle_id"],
                    t_start=t0, t_end=t1, duration=(t1 - t0 + 1) * dt,
                    lateral_move=float(abs(d_a[x5] - d_a[e0])), in_path_duration=(e0 - s0 + 1) * dt,
                    min_ttc=best["min_ttc"], obstacle_gap=best["obstacle_gap"], v_ego=best["v_ego"],
                    v_obstacle=best["v_obstacle"], obstacle_lat=best["obstacle_lat"],
                    ego_is_av=eg.id == "AV", actor_is_av=ac.id == "AV",
                    near_edge=bool(s0 < edge or t1 > last - edge),
                ))
                break   # một event mỗi cặp (ego, Actor)
    return sorted(ev, key=lambda e: (e["t_start"], e["actor_id"], e["other_id"]))
