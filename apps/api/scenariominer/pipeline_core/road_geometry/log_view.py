"""Log gốc quanh sự kiện cho khung so sánh log ↔ esmini trên web (R56, `log_tracks.json`)."""

from __future__ import annotations

import numpy as np

from ..logical import series

OTHERS_RADIUS_M = 60.0      # đối tượng log khác có lúc cách Ego (cùng thời điểm) tới mức này
MAP_RADIUS_M = 80.0         # làn, vạch qua đường có điểm cách đường đi Ego tới mức này
KIND = {"vehicle": "car", "bus": "car", "motorcyclist": "car", "pedestrian": "pedestrian", "cyclist": "cyclist"}


def _pts(a) -> list[list[float]]:
    return [[round(float(x), 2), round(float(y), 2)] for x, y in np.asarray(a, float)]


def _raw(trk, tid, f0: int, f1: int) -> dict | None:
    d = series(trk, tid, f0, f1)
    if d.empty:
        return None
    return dict(t=((d.index.values - f0) / 10).round(2).tolist(), x=d.x.values.round(2).tolist(),
                y=d.y.values.round(2).tolist(), h=d.heading.values.round(3).tolist(),
                speed=d.speed_rep.values.round(2).tolist())


def build_log_tracks(lg: dict, trk, mp: dict, tracks: dict[str, dict]) -> dict:
    """Quỹ đạo log thô (không dựng lại đầu/cuối track) trong cửa sổ [f0, f1] của các thực thể trong `.xosc` c2
    (`tracks` từ `build_c2_scenario`, cùng tên), các đối tượng khác gần Ego, và bản đồ AV2 quanh đường đi Ego.
    Tọa độ bản đồ như `.xodr` c2; t = 0 tại f0 như esmini."""
    f0, f1 = int(lg["f0"]), int(lg["f1"])
    entities, named = {}, set()
    for name, tr in tracks.items():
        raw = _raw(trk, tr["track_id"], f0, f1)
        if raw is not None:
            entities[name] = dict(track_id=str(tr["track_id"]), kind=tr["kind"], **raw)
            named.add(str(tr["track_id"]))

    ego = series(trk, lg["ego_id"], f0, f1)
    ego_xy = ego[["x", "y"]].to_numpy(float)
    ego_at = {int(f): (x, y) for f, x, y in zip(ego.index.values, ego.x.values, ego.y.values)}
    win = trk[(trk.timestep >= f0) & (trk.timestep <= f1)]
    others = []
    for tid, g in win.groupby("track_id"):
        if str(tid) in named:
            continue
        near = [np.hypot(x - ego_at[f][0], y - ego_at[f][1])
                for f, x, y in zip(g.timestep.values, g.x.values, g.y.values) if int(f) in ego_at]
        if not near or min(near) > OTHERS_RADIUS_M:
            continue
        raw = _raw(trk, tid, f0, f1)
        if raw is None:
            continue
        otype = str(g.object_type.iloc[0])
        others.append(dict(track_id=str(tid), object_type=otype, kind=KIND.get(otype, "other"), **raw))

    def near_ego(pts) -> bool:
        pts = np.asarray(pts, float)
        if not len(pts) or not len(ego_xy):
            return False
        d = np.hypot(pts[:, None, 0] - ego_xy[None, ::5, 0], pts[:, None, 1] - ego_xy[None, ::5, 1])
        return bool(d.min() <= MAP_RADIUS_M)

    lanes = [dict(left=_pts(ln["L"]), right=_pts(ln["R"]), intersection=bool(ln["inter"]))
             for ln in mp["lanes"].values() if near_ego(ln["cl"])]
    crossings = [_pts(c.vertices) for c in mp.get("crossings", []) if near_ego(c.vertices)]
    return dict(dt=0.1, duration=float(lg["duration"]), entities=entities, others=others,
                map=dict(lanes=lanes, crossings=crossings))
