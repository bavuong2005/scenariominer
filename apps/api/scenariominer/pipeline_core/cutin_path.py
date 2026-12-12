"""Cut-in theo đường đi thực tế (R43, detector 3.0.0).

Port nhánh `merge` của `cut_in` trong scenariominer-probe (`scenario_probe/detectors.py`), chạy trên bảng
`trk` của `preprocess_tracks`. Không dùng bản đồ làn: tọa độ dọc `s` / ngang `d` đo theo quỹ đạo thật của xe
bị chen, nối thêm `CI_EXT` m thẳng theo hướng cuối, nên đường cong vẫn tính đúng.

Mọi ngưỡng đọc từ `cfg` (khóa `CI_*`, `VEH_DIMS`, `VEH_TYPES`, `DT`, `LAST_FRAME`, `EDGE_FRAMES`); module không
import `detect.py` để tránh vòng import.
"""
from collections.abc import Mapping

import numpy as np
import pandas as pd

_PROJ_BACK, _PROJ_AHEAD = 15.0, 70.0   # m: cửa sổ đoạn đường đi được phép chiếu quanh vị trí xe bị chen


def _wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def _to_frame(px, py, ox, oy, oyaw):
    """tọa độ (dọc, ngang) của điểm (px, py) trong hệ thân xe tại (ox, oy, oyaw)"""
    dx, dy = px - ox, py - oy
    c, s = np.cos(oyaw), np.sin(oyaw)
    return dx * c + dy * s, -dx * s + dy * c


def _fit_dev(path):
    """sai lệch lớn nhất của các điểm path (n, 2) so với đường thẳng hoặc cung tròn khớp nhất"""
    if len(path) < 4:
        return 0.0
    q = path - path.mean(0)
    _, _, vt = np.linalg.svd(q, full_matrices=False)
    dev_line = np.abs(q @ vt[1]).max()
    a_mat = np.c_[q, np.ones(len(q))]
    sol, *_ = np.linalg.lstsq(a_mat, -(q ** 2).sum(1), rcond=None)
    cx, cy = -sol[0] / 2, -sol[1] / 2
    r2 = cx ** 2 + cy ** 2 - sol[2]
    dev_circ = np.abs(np.hypot(q[:, 0] - cx, q[:, 1] - cy) - np.sqrt(r2)).max() if r2 > 0 else np.inf
    return float(min(dev_line, dev_circ))


def _project_many(path, scum, pts, lo, hi):
    """chiếu các điểm pts (m, 2) lên polyline path; điểm k chỉ chiếu lên đoạn nằm trong [lo[k], hi[k]] (m dọc đường)
       -> s (m,), d có dấu (trái +) (m,), góc tiếp tuyến (m,); NaN nếu không có đoạn hợp lệ"""
    a, ab = path[:-1], np.diff(path, axis=0)
    l2 = np.maximum((ab ** 2).sum(1), 1e-9)
    rel = pts[:, None, :] - a[None]
    t = np.clip((rel * ab[None]).sum(2) / l2[None], 0, 1)
    pr = a[None] + t[..., None] * ab[None]
    dist = np.hypot(pts[:, None, 0] - pr[..., 0], pts[:, None, 1] - pr[..., 1])
    allowed = (scum[1:][None] >= lo[:, None]) & (scum[:-1][None] <= hi[:, None])
    dist = np.where(allowed, dist, np.inf)
    m = np.argmin(dist, axis=1)
    r = np.arange(len(pts))
    dm = dist[r, m]
    cross = ab[m, 0] * rel[r, m, 1] - ab[m, 1] * rel[r, m, 0]
    s = scum[m] + t[r, m] * np.sqrt(l2[m])
    bad = ~np.isfinite(dm)
    return (np.where(bad, np.nan, s), np.where(bad, np.nan, np.sign(cross) * dm),
            np.where(bad, np.nan, np.arctan2(ab[m, 1], ab[m, 0])))


class _Track:
    """mảng theo frame của một xe; chỉ dùng chỉ số khi track liên tục (`contig`)"""

    def __init__(self, g, dims):
        g = g.sort_values("timestep")
        self.f0, self.f1 = int(g.timestep.iloc[0]), int(g.timestep.iloc[-1])
        self.xy = g[["x", "y"]].to_numpy(float)
        self.yaw = g.heading.to_numpy(float)
        self.v = g.speed_rep.to_numpy(float)
        self.ok = ~g.accel_implausible.to_numpy(bool)
        self.L, self.W = float(dims[0]), float(dims[1])
        self.contig = len(g) == self.f1 - self.f0 + 1

    def idx(self, frames):
        frames = np.asarray(frames)
        inside = (frames >= self.f0) & (frames <= self.f1)
        return np.where(inside, frames - self.f0, -1)


def _pairs(veh, cfg):
    """mọi cặp (xe bị chen s, xe khác o) theo frame, o nằm trong vùng thô phía trước s (hệ thân s)"""
    # đổi sang mảng NumPy một lần rồi chỉ chọn chỉ số theo frame: cắt DataFrame và dựng DataFrame ở từng frame rất chậm
    tid = veh.track_id.to_numpy()
    code = pd.factorize(tid)[0]
    x, y, yaw = (veh[c].to_numpy(float) for c in ("x", "y", "heading"))
    ok = ~veh.accel_implausible.to_numpy(bool)
    speed, frame = veh.speed_rep.to_numpy(float), veh.timestep.to_numpy()
    order = np.argsort(frame, kind="stable")                # giữ thứ tự dòng gốc trong mỗi frame
    s_rows, o_rows, lons, lats = [], [], [], []
    for idx in np.split(order, np.nonzero(np.diff(frame[order]))[0] + 1):
        s = idx[speed[idx] > cfg["CI_FOLLOWER_V_MIN"]]
        o = idx[speed[idx] > cfg["CI_CUTTER_V_MIN"]]
        lon, lat = _to_frame(x[o][None, :], y[o][None, :], x[s][:, None], y[s][:, None], yaw[s][:, None])
        m = ((lon >= cfg["CI_PAIR_LON_MIN"]) & (lon <= cfg["CI_PAIR_LON_MAX"]) & (np.abs(lat) <= cfg["CI_PAIR_LAT"])
             & (code[s][:, None] != code[o][None, :]))
        si, oi = np.nonzero(m)
        s_rows.append(s[si])
        o_rows.append(o[oi])
        lons.append(lon[si, oi])
        lats.append(lat[si, oi])
    s, o = np.concatenate(s_rows), np.concatenate(o_rows)
    if not len(s):
        return pd.DataFrame()
    return pd.DataFrame({"s": tid[s], "o": tid[o], "f": frame[s].astype("int64"), "lon": np.concatenate(lons),
                         "lat": np.concatenate(lats), "ok": ok[s] & ok[o]})


def _longest(mask):
    run = best = 0
    for x in mask:
        run = run + 1 if x else 0
        best = max(best, run)
    return best


def _entries(in_path, ok, window, span):
    """Mỗi đoạn liên tục xe chen nằm trong đường đi là một lần vào (frame không hợp lệ giữa đoạn không tạo lần vào
    mới). Trả, cho từng đoạn, các chỉ số ứng viên theo thứ tự: frame hợp lệ (`ok`) trong `window`, chỉ trong `span`
    frame đầu của đoạn. Cut-in được ghi tại ứng viên đầu tiên thỏa mọi điều kiện R43: xe trôi vào chậm có thể chỉ đủ
    dịch ngang vài frame sau lúc chạm đường đi; giới hạn `span` giữ cửa sổ kiểm quy kết sát lúc vào, để thao tác của
    chính xe bị chen ngay trước đó không trượt ra khỏi cửa sổ."""
    edges = np.nonzero(np.diff(np.r_[0, in_path.astype(int), 0]))[0]
    return [np.nonzero(ok[a:min(b, a + span)] & window[a:min(b, a + span)])[0] + a
            for a, b in zip(edges[::2], edges[1::2])]


def _merge_start(j, j_ref, frames, d, gap, ang, fin, out, i_s, i_o, sub, cut, hw, d_in, cfg):
    """Kiểm một lần vào đường đi, ghi nhận tại chỉ số j. Điều kiện của xe chen (dịch ngang, THW, đi cùng hướng sau
       đó) đo tại j; điều kiện quy kết (xe bị chen giữ quỹ đạo, đổi hướng, tự dịch ngang) đo tới `j_ref` = lúc xe chen
       vừa chạm đường đi. Trả chỉ số i lúc bắt đầu tiếp cận nếu là cut-in kiểu merge, ngược lại None."""
    ci = np.nonzero(out[:j] & (frames[:j] >= frames[j] - cfg["CI_LOOKBACK"]))[0]      # ngoài đường đi trong 4 s trước
    if not len(ci):
        return None
    side = np.sign(d[ci[-1]])
    ci = ci[np.sign(d[ci]) == side]
    i = ci[np.argmax(np.abs(d[ci]))]                                         # lúc xa đường đi nhất
    if abs(d[i]) - abs(d[j]) < max(cfg["CI_MOVE"], cfg["CI_MOVE_FRAC"] * hw):
        return None
    v_s = sub.v[i_s[j]]
    if v_s < cfg["CI_FOLLOWER_V_MIN"] or gap[j] / max(v_s, 0.1) > cfg["CI_THW"]:
        return None
    # merge: sau khi vào ở trong đường đi, phía trước, cùng hướng, liên tục >= CI_AFTER frame (trong CI_POST frame)
    a = slice(j, min(j + cfg["CI_POST"] + 1, len(frames)))
    inside = fin[a] & (np.abs(d[a]) <= d_in + cfg["CI_OUT_M"]) & (gap[a] >= 0)
    if _longest(inside & (ang[a] <= np.radians(cfg["CI_ALIGN_DEG"]))) < cfg["CI_AFTER"]:
        return None
    # quy kết: chính xe chen là bên chen vào, không phải xe bị chen tự rẽ / đổi làn
    e_ = min(j_ref + cfg["CI_AFTER"], len(frames) - 1)
    turn_s = abs(_wrap(sub.yaw[i_s[e_]] - sub.yaw[i_s[i]]))
    turn_o = abs(_wrap(cut.yaw[i_o[e_]] - cut.yaw[i_o[i]]))
    if turn_s - turn_o > np.radians(cfg["CI_TURN_MARGIN_DEG"]):
        return None
    sf = np.arange(max(sub.f0, frames[i] - cfg["CI_PRE"]), min(frames[j_ref] + cfg["CI_AFTER"], sub.f1) + 1) - sub.f0
    if _fit_dev(sub.xy[sf]) > cfg["CI_SUBJ_DEV"]:
        return None
    sig = np.sign(d[i])
    s_tow = sig * _to_frame(*sub.xy[i_s[j_ref]], *sub.xy[i_s[i]], sub.yaw[i_s[i]])[1]
    sig_o = np.sign(_to_frame(*sub.xy[i_s[i]], *cut.xy[i_o[i]], cut.yaw[i_o[i]])[1])
    o_tow = sig_o * _to_frame(*cut.xy[i_o[j_ref]], *cut.xy[i_o[i]], cut.yaw[i_o[i]])[1]
    if s_tow > cfg["CI_SUBJ_TOW"] and s_tow > o_tow + cfg["CI_ATTR_MARGIN"]:
        return None
    return i


def _mode_lane(lanes, idx):
    """làn gặp nhiều nhất trong các chỉ số `idx` (bỏ None); None nếu không frame nào có làn"""
    vals = [lanes[k] for k in idx if 0 <= k < len(lanes) and lanes[k] is not None]
    return max(set(vals), key=vals.count) if vals else None


def _follows(a, b, lane_graph, hops):
    """làn b nằm trên chuỗi nối tiếp (successor) từ làn a trong tối đa `hops` bước"""
    if a == b:
        return True
    frontier, seen = [a], {a}
    for _ in range(hops):
        nxt = []
        for x in frontier:
            for y in lane_graph.get(x, ()):
                if y == b:
                    return True
                if y not in seen:
                    seen.add(y)
                    nxt.append(y)
        frontier = nxt
    return False


def detect_cut_ins_path(trk: pd.DataFrame, cfg: Mapping, lane_fn=None, lane_graph=None) -> list[dict]:
    """Cut-in R43 trên bảng `trk` của `preprocess_tracks`. Mỗi cặp (xe chen, xe bị chen) tối đa một event cho
    mỗi lần tiếp cận. Event giữ trường của detector dựa làn; `from_lane`/`to_lane` = None.

    R54 (khi có `lane_fn(xy, heading) -> mảng lane id` và `lane_graph` {lane: [successor]}): bỏ ca xe chen giữ làn
    hoặc đi theo làn (làn sau khi vào nằm trên chuỗi successor của làn lúc bắt đầu tiếp cận): khi đó chính xe bị chen
    đổi làn, hai xe chạy song song, hay xe chen rẽ từ đường ngang theo làn giao lộ. Không xác định được làn ở một
    trong hai thời điểm thì giữ như R43, ghi `cutter_lane_change` = None."""
    veh = trk[trk.object_type.isin(cfg["VEH_TYPES"]) & (trk.category >= 1)]
    if veh.empty:
        return []
    p = _pairs(veh, cfg)
    if p.empty:
        return []
    p["near"] = (p.lon > 0) & (p.lat.abs() <= cfg["CI_NEAR_LAT"]) & p.ok
    p = p[p.groupby(["s", "o"]).near.transform("any")]
    tr = {tid: _Track(g, cfg["VEH_DIMS"][g.object_type.iloc[0]]) for tid, g in veh.groupby("track_id")}
    last, win, dt = cfg["LAST_FRAME"], cfg["CI_WINDOW"], cfg["DT"]
    lookback, after = cfg["CI_LOOKBACK"], cfg["CI_AFTER"]
    ev = []
    lane_cache = {}

    def cutter_changed_lane(o, cut, i_o_i, i_o_e):
        if lane_fn is None or lane_graph is None:
            return None
        if o not in lane_cache:
            lane_cache[o] = lane_fn(cut.xy, cut.yaw)
        la = _mode_lane(lane_cache[o], range(i_o_i - 2, i_o_i + 3))
        lb = _mode_lane(lane_cache[o], range(i_o_e - 2, i_o_e + 3))
        if la is None or lb is None:
            return None
        return not _follows(la, lb, lane_graph, cfg["CI_LANE_HOPS"])

    for (s, o), g in p.groupby(["s", "o"]):
        sub, cut = tr[s], tr[o]
        if not (sub.contig and cut.contig):
            continue
        accepted = []                                   # frame lúc vào của các event đã nhận cho cặp này
        hw, half_len = (sub.W + cut.W) / 2, (sub.L + cut.L) / 2
        f_near = np.sort(g.f.values[g.near.values])
        brk = np.nonzero(np.diff(f_near) > 1)[0]
        for r0, r1 in zip(f_near[np.r_[0, brk + 1]], f_near[np.r_[brk, len(f_near) - 1]]):
            fr = np.arange(max(sub.f0, r0 - lookback - 5), min(sub.f1, r1 + cfg["CI_HORIZON"]) + 1)
            if len(fr) < 10:
                continue
            path = sub.xy[fr - sub.f0]
            yl = sub.yaw[fr[-1] - sub.f0]
            path = np.vstack([path, path[-1] + cfg["CI_EXT"] * np.array([np.cos(yl), np.sin(yl)])])
            scum = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
            frames = np.arange(r0 - lookback, r1 + 2 * after + 1)
            i_s, i_o = sub.idx(frames), cut.idx(frames)
            have = (i_s >= 0) & (i_o >= 0) & (frames >= fr[0]) & (frames <= fr[-1])
            frames, i_s, i_o = frames[have], i_s[have], i_o[have]
            if len(frames) < after:
                continue
            ss = scum[frames - fr[0]]
            sc, d, tang = _project_many(path, scum, cut.xy[i_o], ss - _PROJ_BACK, ss + _PROJ_AHEAD)
            gap = sc - ss - half_len
            ang = np.abs(_wrap(cut.yaw[i_o] - tang))
            okk = sub.ok[i_s] & cut.ok[i_o]
            fin = np.isfinite(d)
            d_in = hw - min(sub.W, cut.W) * cfg["CI_IN_FRAC"]
            with np.errstate(invalid="ignore"):
                in_path = fin & (np.abs(d) <= d_in) & (gap >= 0)
                out = fin & (np.abs(d) >= hw + cfg["CI_OUT_M"]) & (gap >= -2 * half_len) & okk
            for cands in _entries(in_path, okk, (frames >= r0 - 5) & (frames <= r1), after):
                hit = None
                for j in cands:
                    f = int(frames[j])
                    if accepted:
                        # R43: một event cho mỗi lần tiếp cận. Lần vào sau chỉ tính khi xe chen đã thật sự ra ngoài
                        # đường đi sau lần đã nhận (cũng loại lần vào trùng giữa các run gần nhau của cùng cặp).
                        between = (frames > accepted[-1]) & (frames < f)
                        if f <= accepted[-1] or not out[between].any():
                            break
                    i = _merge_start(j, cands[0], frames, d, gap, ang, fin, out, i_s, i_o, sub, cut, hw, d_in, cfg)
                    if i is not None:
                        hit = (j, i, f)
                        break
                if hit is None:
                    continue
                j, i, f = hit
                e_ = min(cands[0] + after, len(frames) - 1)
                lane_change = cutter_changed_lane(o, cut, int(i_o[i]), int(i_o[e_]))
                if lane_change is False:          # R54: xe chen giữ làn / theo làn => không phải xe chen
                    continue
                accepted.append(f)
                t0, t1 = max(f - win, 0), min(f + win, last)
                v_s, v_o = float(sub.v[i_s[j]]), float(cut.v[i_o[j]])
                closing = v_s - v_o * np.cos(ang[j])
                ev.append(dict(
                    event_type="cut_in", actor_id=str(o), other_id=str(s), t_start=t0, t_end=t1,
                    # side = hướng xe chen dịch ngang (như bản dựa làn): đến từ bên trái => sang phải
                    duration=(t1 - t0) * dt, side="right" if d[i] > 0 else "left", from_lane=None, to_lane=None,
                    follower_is_ego=(str(s) == "AV"),
                    near_edge=bool(t0 < cfg["EDGE_FRAMES"] or t1 > last - cfg["EDGE_FRAMES"]),
                    # hai trường giữ nghĩa bản dựa làn: khoảng cách tâm–tâm dọc theo hướng xe chen lúc vào, và vị trí
                    # ngang của xe bị chen trong hệ xe chen lúc bắt đầu tiếp cận (xe chen từ trái => âm)
                    gap_at_cut_in=float(-_to_frame(*sub.xy[i_s[j]], *cut.xy[i_o[j]], cut.yaw[i_o[j]])[0]),
                    lateral_offset_initial=float(_to_frame(*sub.xy[i_s[i]], *cut.xy[i_o[i]], cut.yaw[i_o[i]])[1]),
                    v_cutter=v_o, v_follower=v_s,
                    ttc_at_cut_in=float(gap[j] / closing) if closing > 0.1 else float("inf"),
                    cutter_lane_change=lane_change))
    return sorted(ev, key=lambda e: (e["t_start"], e["actor_id"], e["other_id"]))
