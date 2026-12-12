"""Đặc trưng cho model của detector (luật nới lỏng + ML, R25a), tính thẳng từ log và bản đồ AV2.

Chỉ cần (bảng `trk`, bản đồ `mp`, actor, other, khung bắt đầu/kết thúc), không cần trường nào do detector tính,
nên dùng được cho ứng viên của mọi phiên bản detector (nhãn v2, v3) và lúc chạy thật.
"""
import math

import numpy as np

from .cutin_path import _fit_dev, _follows, _mode_lane, _project_many
from .detect import DETECTOR_CFG, assign_lanes, dist_to_polyline, wrap

NAN = math.nan
TYPES = ("cut_in", "hard_braking", "pedestrian_crossing")
VEHICLE_LANES = ("VEHICLE", "BUS")
CUT_IN_FEATURES = (
    "ang_entry", "closing", "cutter_bus", "cutter_category", "cutter_drift", "cutter_drift_post",
    "cutter_drift_pre", "cutter_fit_dev", "cutter_inter_post", "cutter_inter_pre", "cutter_is_av",
    "cutter_lane_change", "cutter_len", "cutter_max_acc", "cutter_noise", "cutter_on_lane", "cutter_pre_len",
    "cutter_toward", "cutter_turn", "cutter_v_min", "cutter_v_pre", "d_entry", "d_max_pre", "d_move", "d_post",
    "drift_share", "drift_share_post", "drift_share_pre", "entry_frame", "follower_bus", "follower_category",
    "follower_drift", "follower_drift_post", "follower_drift_pre", "follower_fit_dev", "follower_inter",
    "follower_is_av", "follower_lane_change", "follower_len", "follower_min_acc", "follower_noise",
    "follower_toward", "follower_turn", "follower_turn_whole", "gap_entry", "inside_pre", "lane_change_diff",
    "min_gap_post", "neighbor_pre", "rel_yaw_post", "rel_yaw_pre", "same_lane_post", "same_lane_pre", "stay_frames",
    "thw_entry", "toward_diff", "ttc_entry", "turn_diff", "v_cutter", "v_follower",
)


class Track:
    """Track theo khung 0..109, khung không có dữ liệu là NaN."""

    def __init__(self, g, mp, lanes=True):
        g = g.sort_values("timestep")
        n = DETECTOR_CFG["LAST_FRAME"] + 1
        f = g.timestep.to_numpy(int)
        self.f, self.has = f, np.zeros(n, bool)
        self.has[f] = True
        self.type = g.object_type.iloc[0]
        self.category = float(g.category.iloc[0])
        self.len = len(g)
        for name, col in (("x", "x"), ("y", "y"), ("yaw", "heading"), ("v", "speed_rep"), ("vp", "speed_pos"),
                          ("a", "accel_rep"), ("ap", "accel_pos"), ("bad", "accel_implausible"),
                          ("xr", "x_raw"), ("yr", "y_raw")):
            arr = np.full(n, np.nan)
            arr[f] = g[col].to_numpy(float)
            setattr(self, name, arr)
        self.lane = [None] * n
        self.ang = np.full(n, np.nan)
        if lanes:
            xy = g[["x", "y"]].to_numpy(float)
            lid, ang = assign_lanes(xy, g.heading.to_numpy(float), mp)
            for k, fr in enumerate(f):
                self.lane[fr] = lid[k]
            self.ang[f] = ang
        self.L, self.W = DETECTOR_CFG["VEH_DIMS"].get(self.type, DETECTOR_CFG["VEH_DIMS"]["vehicle"])

    def xy(self, fr):
        return np.array([self.x[fr], self.y[fr]])


def _m(a, fn=np.nanmean):
    a = np.asarray(a, float)
    return float(fn(a)) if np.isfinite(a).any() else NAN


def _w(a, lo, hi):
    """a[lo..hi] kẹp vào [0, n)"""
    return a[max(lo, 0):max(min(hi + 1, len(a)), 0)]


def _ang_mean(yaw):
    yaw = yaw[np.isfinite(yaw)]
    return float(np.arctan2(np.sin(yaw).mean(), np.cos(yaw).mean())) if len(yaw) else NAN


def _yaw_moving(t, lo, hi):
    """hướng trung bình trong [lo, hi] khi xe chạy > 1 m/s"""
    y, v = _w(t.yaw, lo, hi), _w(t.v, lo, hi)
    return _ang_mean(y[v > 1.0]) if len(y) else NAN


def _dang(a, b):
    return float(np.degrees(abs(wrap(a - b)))) if np.isfinite(a) and np.isfinite(b) else NAN


def _drift(t, lo, hi):
    """quãng dịch ngang tích lũy (m, trái +) so với hướng tâm làn từ khung lo tới hi; không phụ thuộc việc đổi làn"""
    lo, hi = max(lo, 0), min(hi, len(t.x) - 1)
    fr = np.arange(lo, hi + 1)
    fr = fr[t.has[fr]]
    if len(fr) < 5:
        return NAN
    ang = t.ang[fr]
    ok = np.isfinite(ang)
    if ok.mean() < 0.5:
        return NAN
    un = np.interp(fr, fr[ok], np.unwrap(ang[ok]))
    dx, dy = np.diff(t.x[fr]), np.diff(t.y[fr])
    return float((-dx * np.sin(un[:-1]) + dy * np.cos(un[:-1])).sum())


def _noise(t, lo, hi):
    """sai khác giữa tốc độ đo và tốc độ suy từ vị trí (m/s)"""
    return _m(np.abs(_w(t.v, lo, hi) - _w(t.vp, lo, hi)))


def _lane_feat(t, f, tail=2):
    return _mode_lane(t.lane, range(f - tail, f + tail + 1))


def _inter_ratio(t, lo, hi, mp):
    ls = [x for x in t.lane[max(lo, 0):hi + 1] if x is not None]
    return float(np.mean([mp["lanes"][x]["inter"] for x in ls])) if ls else NAN


def _entry(sub, cut, t0, t1, cfg):
    """khung xe chen vào đường đi của xe bị chen + chuỗi (khung, d, gap, góc) trong ±5 s quanh cửa sổ sự kiện"""
    fs = sub.f
    path = np.c_[sub.x[fs], sub.y[fs]]
    end = path[-1] + cfg["CI_EXT"] * np.array([np.cos(sub.yaw[fs[-1]]), np.sin(sub.yaw[fs[-1]])])
    path = np.vstack([path, end])
    cum = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
    s_of = np.full(len(sub.x), np.nan)
    s_of[fs] = cum[:-1]
    centre = t0 + cfg["CI_WINDOW"] if t0 > 0 else t1 - cfg["CI_WINDOW"]
    fr = np.arange(max(centre - 55, 0), min(centre + 45, cfg["LAST_FRAME"]) + 1)
    fr = fr[sub.has[fr] & cut.has[fr]]
    if len(fr) < 10:
        return None
    ss = s_of[fr]
    sc, d, tang = _project_many(path, cum, np.c_[cut.x[fr], cut.y[fr]], ss - 15.0, ss + 70.0)
    gap = sc - ss - (sub.L + cut.L) / 2
    ang = np.abs(wrap(cut.yaw[fr] - tang))
    hw = (sub.W + cut.W) / 2
    d_in = hw - min(sub.W, cut.W) * cfg["CI_IN_FRAC"]
    with np.errstate(invalid="ignore"):
        inside = (np.abs(d) <= d_in) & (gap >= 0) & (fr >= t0) & (fr <= t1)
    near = np.nonzero(inside)[0]
    j = int(near[np.argmin(np.abs(fr[near] - centre))]) if len(near) else int(np.argmin(np.abs(fr - centre)))
    return fr, d, gap, ang, hw, d_in, j


def cut_in_features(trk, mp, actor, other, t0, t1, cfg=DETECTOR_CFG):
    by = {k: g for k, g in trk[trk.track_id.isin([actor, other])].groupby("track_id")}
    if actor not in by or other not in by:
        return {}
    cut, sub = Track(by[actor], mp), Track(by[other], mp)
    en = _entry(sub, cut, t0, t1, cfg)
    if en is None:
        return {}
    fr, d, gap, ang, hw, d_in, j = en
    f = int(fr[j])
    v_s, v_c = sub.v[f], cut.v[f]
    pre, post = (f - 40, f - 20), (f + 10, f + 30)
    out = dict(
        entry_frame=f, gap_entry=float(gap[j]), thw_entry=float(gap[j] / max(v_s, 0.1)), v_follower=float(v_s),
        v_cutter=float(v_c), closing=float(v_s - v_c * math.cos(ang[j])) if np.isfinite(ang[j]) else NAN,
        ang_entry=float(np.degrees(ang[j])), d_entry=float(abs(d[j])),
    )
    out["ttc_entry"] = min(out["gap_entry"] / out["closing"], 20.0) if out["closing"] > 0.1 else 20.0
    # hướng
    yc0, yc1 = _yaw_moving(cut, *pre), _yaw_moving(cut, *post)
    ys0, ys1 = _yaw_moving(sub, *pre), _yaw_moving(sub, *post)
    out["cutter_turn"], out["follower_turn"] = _dang(yc0, yc1), _dang(ys0, ys1)
    out["rel_yaw_pre"], out["rel_yaw_post"] = _dang(yc0, ys0), _dang(yc1, ys1)
    out["turn_diff"] = out["cutter_turn"] - out["follower_turn"]
    out["follower_turn_whole"] = _dang(_yaw_moving(sub, f - 50, f - 35), _yaw_moving(sub, f + 15, f + 30))
    # dịch ngang so với hướng làn (đổi làn thật của từng xe)
    for name, lo, hi in (("", f - 35, f + 15), ("_pre", f - 35, f), ("_post", f, f + 25)):
        dc, ds = _drift(cut, lo, hi), _drift(sub, lo, hi)
        out[f"cutter_drift{name}"], out[f"follower_drift{name}"] = abs(dc), abs(ds)
        out[f"drift_share{name}"] = abs(dc) / (abs(dc) + abs(ds) + 0.3) if np.isfinite(dc + ds) else NAN
    # dấu: xe chen từ bên trái (d > 0) phải trôi sang phải (âm)
    k = np.nonzero(np.isfinite(d[:j + 1]))[0]
    side = np.sign(d[k[np.argmax(np.abs(d[k]))]]) if len(k) else NAN
    out["cutter_toward"] = float(-side * _drift(cut, f - 35, f + 15))
    out["follower_toward"] = float(side * _drift(sub, f - 35, f + 15))
    out["toward_diff"] = out["cutter_toward"] - out["follower_toward"]
    # lệch ngang theo đường đi xe bị chen
    out["d_max_pre"] = _m(np.abs(d[max(j - 40, 0):j + 1]), np.nanmax)
    out["d_move"] = out["d_max_pre"] - out["d_entry"]
    out["d_post"] = _m(np.abs(d[j + 10:j + 31]))
    with np.errstate(invalid="ignore"):
        inside = (np.abs(d) <= d_in + 0.3) & (gap >= 0)
    out["stay_frames"] = float(inside[j:j + 41].sum())
    out["inside_pre"] = float(inside[max(j - 40, 0):j].sum())
    out["follower_fit_dev"] = _fit_dev(np.c_[_w(sub.x, f - 40, f + 10), _w(sub.y, f - 40, f + 10)][
        np.isfinite(_w(sub.x, f - 40, f + 10))])
    out["cutter_fit_dev"] = _fit_dev(np.c_[_w(cut.x, f - 40, f + 10), _w(cut.y, f - 40, f + 10)][
        np.isfinite(_w(cut.x, f - 40, f + 10))])
    # làn bản đồ
    graph = {k: v["succ"] for k, v in mp["lanes"].items()}
    c0, c1 = _lane_feat(cut, f - 30, 5), _lane_feat(cut, f + 10, 5)
    s0, s1 = _lane_feat(sub, f - 30, 5), _lane_feat(sub, f + 10, 5)

    def changed(a, b):
        return NAN if a is None or b is None else float(not _follows(a, b, graph, 8))

    out["cutter_lane_change"], out["follower_lane_change"] = changed(c0, c1), changed(s0, s1)
    out["lane_change_diff"] = out["cutter_lane_change"] - out["follower_lane_change"]
    out["same_lane_post"] = NAN if c1 is None or s1 is None else float(
        c1 == s1 or _follows(s1, c1, graph, 4) or _follows(c1, s1, graph, 4))
    out["same_lane_pre"] = NAN if c0 is None or s0 is None else float(
        c0 == s0 or _follows(s0, c0, graph, 4) or _follows(c0, s0, graph, 4))
    if s0 is not None and c0 is not None:
        ln = mp["lanes"][s0]
        out["neighbor_pre"] = float(c0 in (ln["left"], ln["right"]))
    else:
        out["neighbor_pre"] = NAN
    out["cutter_inter_pre"], out["cutter_inter_post"] = _inter_ratio(cut, *pre, mp), _inter_ratio(cut, f, f + 20, mp)
    out["follower_inter"] = _inter_ratio(sub, f - 20, f + 20, mp)
    out["cutter_on_lane"] = _m([float(x is not None) for x in _w(cut.lane, f - 40, f + 20)])
    # động học và nhiễu track
    out["cutter_v_pre"], out["cutter_v_min"] = _m(_w(cut.v, *pre)), _m(_w(cut.v, f - 40, f + 10), np.nanmin)
    out["follower_min_acc"] = _m(_w(sub.a, f - 10, f + 30), np.nanmin)
    out["cutter_max_acc"] = _m(_w(cut.a, f - 20, f + 20), np.nanmax)
    out["min_gap_post"] = _m(gap[j:j + 31], np.nanmin)
    out["cutter_noise"], out["follower_noise"] = _noise(cut, f - 30, f + 20), _noise(sub, f - 30, f + 20)
    out["cutter_len"], out["follower_len"] = float(cut.len), float(sub.len)
    out["cutter_pre_len"] = float(f - cut.f[0])
    out["cutter_category"], out["follower_category"] = cut.category, sub.category
    out["follower_is_av"], out["cutter_is_av"] = float(other == "AV"), float(actor == "AV")
    out["cutter_bus"], out["follower_bus"] = float(cut.type == "bus"), float(sub.type == "bus")
    return out


def hard_braking_features(trk, mp, actor, other, t0, t1, cfg=DETECTOR_CFG):
    g = trk[trk.track_id == actor]
    if g.empty:
        return {}
    t = Track(g, mp)
    a, ap = _w(t.a, t0, t1), _w(t.ap, t0, t1)
    both = np.fmax(a, ap)
    out = dict(
        duration=(t1 - t0 + 1) * cfg["DT"], acc_rep_min=_m(a, np.nanmin), acc_pos_min=_m(ap, np.nanmin),
        acc_both_min=_m(both, np.nanmin), acc_both_mean=_m(both), acc_gap=_m(np.abs(a - ap)),
        v_start=_m(_w(t.v, t0 - 3, t0)), v_end=_m(_w(t.v, t1, t1 + 3)), v_min_after=_m(_w(t.v, t1, t1 + 30), np.nanmin),
        dv_rep=_m(_w(t.v, t0 - 5, t0)) - _m(_w(t.v, t1, t1 + 5)),
        dv_pos=_m(_w(t.vp, t0 - 5, t0)) - _m(_w(t.vp, t1, t1 + 5)),
        noise=_noise(t, t0 - 10, t1 + 10), noise_track=_noise(t, 0, 109),
        acc_std=_m(_w(t.ap, t0 - 20, t1 + 20), np.nanstd), bad_ratio=_m(_w(t.bad, t0 - 20, t1 + 20)),
        acc_max_around=_m(_w(t.ap, t0 - 20, t1 + 20), np.nanmax),
        turn=_dang(_yaw_moving(t, t0 - 15, t0), _yaw_moving(t, t1, t1 + 15)),
        raw_jump=_m(np.abs(np.hypot(_w(t.xr, t0 - 10, t1 + 10) - _w(t.x, t0 - 10, t1 + 10),
                                    _w(t.yr, t0 - 10, t1 + 10) - _w(t.y, t0 - 10, t1 + 10))), np.nanmax),
        track_len=float(t.len), category=t.category, is_av=float(actor == "AV"), is_bus=float(t.type == "bus"),
        inter=_inter_ratio(t, t0, t1, mp), on_lane=_m([float(x is not None) for x in _w(t.lane, t0, t1)]),
        frames_below_35=float((np.fmax(_w(t.a, t0 - 5, t1 + 5), _w(t.ap, t0 - 5, t1 + 5)) < -3.5).sum()),
    )
    out["dv_gap"] = abs(out["dv_rep"] - out["dv_pos"])
    out["dv_ratio"] = out["dv_rep"] / max(out["v_start"], 0.1)
    return out


def pedestrian_features(trk, mp, actor, other, t0, t1, cfg=DETECTOR_CFG):
    g = trk[trk.track_id == actor].sort_values("timestep")
    d = g[(g.timestep >= t0) & (g.timestep <= t1)]
    if len(d) < 3:
        return {}
    xy = d[["x", "y"]].to_numpy(float)
    step = np.hypot(*np.diff(xy, axis=0).T)
    disp = float(np.hypot(*(xy[-1] - xy[0])))
    mv = np.arctan2(*(xy[-1] - xy[0])[::-1])
    veh, bike = np.zeros(len(d), bool), np.zeros(len(d), bool)
    inter = np.zeros(len(d), bool)
    crossed, cross_ang, lat_span, depth = 0, [], [], np.zeros(len(d))
    for ln in mp["lanes"].values():
        ins = ln["poly"].contains_points(xy)
        if not ins.any():
            continue
        if ln["type"] not in VEHICLE_LANES:
            bike |= ins
            continue
        veh |= ins
        inter |= ins & ln["inter"]
        crossed += 1
        _, ang = dist_to_polyline(xy[ins], ln["cl"])
        a = _ang_mean(ang)
        cross_ang.append(np.degrees(abs(wrap(mv - a))))
        rel = xy - xy[0]
        lat = -rel[:, 0] * np.sin(a) + rel[:, 1] * np.cos(a)
        lat_span.append(float(np.ptp(lat)))
        for side in ("L", "R"):
            dd, _ = dist_to_polyline(xy[ins], ln[side])
            depth[ins] = np.maximum(depth[ins], np.minimum(dd, 3))
    cw = np.zeros(len(d), bool)
    cw_near = np.zeros(len(d), bool)
    for c in mp["crossings"]:
        cw |= c.contains_points(xy)
        cw_near |= c.contains_points(xy, radius=1.5) | c.contains_points(xy, radius=-1.5)
    ca = [min(x, 180 - x) for x in cross_ang]
    whole = g[["x", "y"]].to_numpy(float)
    vehs = trk[trk.object_type.isin(cfg["VEH_TYPES"]) & (trk.category >= 1)
               & trk.timestep.between(t0, t1)].merge(d[["timestep", "x", "y"]], on="timestep", suffixes=("", "_p"))
    dist = np.hypot(vehs.x - vehs.x_p, vehs.y - vehs.y_p)
    moving = vehs.speed_rep >= 2.0
    path = float(step.sum())
    return dict(
        duration=(t1 - t0 + 1) * cfg["DT"], v_mean=float(d.speed_rep.mean()), v_max=float(d.speed_rep.max()),
        v_std=float(d.speed_rep.std()), noise=float((d.speed_rep - d.speed_pos).abs().mean()), disp=disp, path=path,
        straight=disp / max(path, 0.1), v_net=disp / max((len(d) - 1) * cfg["DT"], 0.1),
        on_vehicle_lane=float(veh.mean()), vehicle_lane_s=float(veh.sum() * cfg["DT"]), on_bike_lane=float(bike.mean()),
        on_inter=float(inter.mean()), lanes_crossed=float(crossed), cross_angle=max(ca) if ca else NAN,
        lat_span=max(lat_span) if lat_span else 0.0, lane_depth=float(depth.max()), in_cw=float(cw.mean()),
        near_cw=float(cw_near.mean()), category=float(g.category.iloc[0]), track_len=float(len(g)),
        near_edge=float(t0 < cfg["EDGE_FRAMES"] or t1 > cfg["LAST_FRAME"] - cfg["EDGE_FRAMES"]), t_start=float(t0),
        disp_track=float(np.hypot(*(whole[-1] - whole[0]))),
        min_veh=float(dist.min()) if len(dist) else 60.0,
        min_veh_moving=float(dist[moving].min()) if moving.any() else 60.0,
    )


_FN = {"cut_in": cut_in_features, "hard_braking": hard_braking_features, "pedestrian_crossing": pedestrian_features}


def ml_features(event_type, trk, mp, actor, other, t0, t1) -> dict[str, float]:
    raw = _FN[event_type](trk, mp, str(actor), None if other is None else str(other), int(t0), int(t1))
    return {k: (float(v) if v is not None and math.isfinite(float(v)) else NAN) for k, v in raw.items()}
