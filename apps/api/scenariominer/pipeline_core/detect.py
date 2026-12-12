"""Chuẩn hóa quỹ đạo AV2 và phát hiện sự kiện (port từ `run01_batch.py`, bộ dò v2).

Mọi hàm nhận cấu hình qua tham số `cfg`; module không đọc biến môi trường và không ghi file.
"""
import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType

import numpy as np
import pandas as pd
from matplotlib.path import Path as MplPath
from scipy.signal import savgol_filter

from . import EVENT_TYPES
from .cutin_path import _project_many, detect_cut_ins_path
from .cutout import detect_cut_out
from .oncoming import detect_oncoming_intrusion

DETECTOR_CFG = MappingProxyType(dict(
    DT=0.1,                 # 10 Hz
    LAST_FRAME=109,         # AV2 motion forecasting: 110 frame (0..109)
    TRIM=15,                # bỏ 1,5 s đầu/cuối khi tính gia tốc: AV2 xử lý sai 1,5 s ở mỗi đầu (arXiv 2308.13839)
    ACC_MIN=-8.0, ACC_MAX=5.0,  # gia tốc hợp lý (Punzo et al., dùng trong arXiv 2308.13839); ngoài khoảng => nhiễu
    SPEED_OUTLIER_DV=10.0,  # |dv/dt| > 10 m/s^2 => vận tốc ngoại lai, nội suy lại (arXiv 2308.13839)
    SG_WIN=9, SG_POLY=2,    # Savitzky–Golay
    VEH_TYPES=("vehicle", "bus", "motorcyclist"),
    # Cut-in theo đường đi thực tế (R43, cutin_path.py). Frame @10 Hz, góc bằng độ.
    CI_PAIR_LON_MIN=-15.0, CI_PAIR_LON_MAX=60.0, CI_PAIR_LAT=15.0,  # lọc thô cặp xe (hệ thân xe bị chen)
    CI_NEAR_LAT=4.0,        # m, xe chen ở phía trước và lệch ngang <= 4 m => xét tiếp
    CI_FOLLOWER_V_MIN=2.0,  # m/s, xe bị chen đang chạy
    CI_CUTTER_V_MIN=1.0,    # m/s
    CI_LOOKBACK=40,         # frame (4 s) nhìn lại: xe chen phải ở ngoài đường đi
    CI_HORIZON=70,          # frame quỹ đạo xe bị chen lấy làm đường đi phía trước
    CI_EXT=80.0,            # m nối thẳng theo hướng cuối
    CI_OUT_M=0.3,           # m: ngoài đường đi khi |d| >= hw + 0,3
    CI_IN_FRAC=1 / 3,       # vào đường đi khi thân chồng ngang >= 1/3 bề rộng xe hẹp hơn
    CI_MOVE=1.0, CI_MOVE_FRAC=0.8,  # dịch ngang >= max(1 m; 0,8 * hw)
    CI_THW=2.0,             # s, khoảng hở / tốc độ xe bị chen lúc vào
    CI_ALIGN_DEG=20.0,      # sau khi vào: lệch hướng với đường đi <= 20 độ ...
    CI_AFTER=10,            # ... liên tục >= 10 frame (1 s)
    CI_POST=30,             # ... trong 30 frame (3 s) sau lúc vào
    CI_PRE=20,              # frame (2 s) trước lúc tiếp cận dùng để kiểm xe bị chen giữ quỹ đạo
    CI_SUBJ_DEV=0.8,        # m, sai lệch tối đa khỏi một cung tròn / đường thẳng
    CI_TURN_MARGIN_DEG=10.0,  # xe bị chen không đổi hướng nhiều hơn xe chen quá 10 độ
    CI_SUBJ_TOW=1.0, CI_ATTR_MARGIN=0.5,  # xe bị chen không tự dịch về phía xe chen > 1 m và > xe chen + 0,5 m
    CI_WINDOW=15,           # frame: cửa sổ event ±1,5 s quanh lúc vào
    CI_LANE_HOPS=8,         # R54: làn của xe chen sau khi vào nối tiếp (successor) từ làn lúc tiếp cận trong <= 8 bước
                            # => xe chen giữ làn / rẽ theo làn, không chen (xe bị chen tự đổi làn, chạy song song...)
    VEH_DIMS={"vehicle": [4.6, 1.9], "bus": [11.0, 2.6], "motorcyclist": [2.0, 0.8]},  # dài, rộng (m); AV2 không có
    # Hard braking
    BRAKE_THR=-3.0,         # m/s^2, cả 2 kênh phải dưới ngưỡng
    BRAKE_MIN_FRAMES=5,     # >= 0.5 s
    BRAKE_MIN_V0=5.0,       # tốc độ đầu tối thiểu (m/s)
    BRAKE_THR_ALT=-3.4,     # 0,35 g: ngưỡng quy ước trong nghiên cứu phanh gấp, báo cáo song song
    BRAKE_EMERGENCY=-6.0,   # Euro NCAP CCRb: xe trước phanh 6 m/s^2
    # R54: phanh gấp chỉ tính khi có xe phía sau bị ảnh hưởng
    BRAKE_FOLLOW_TTC=3.0,   # s, TTC xe sau (tốc độ hiện tại) <= 3 s ...
    BRAKE_FOLLOW_THW=3.0,   # s, ... hoặc THW = khoảng hở / tốc độ xe sau <= 3 s (FHWA SSAM 3 s)
    BRAKE_FOLLOW_LAT=1.5,   # m, xe sau cách đường đã đi của xe phanh <= 1,5 m (cùng làn)
    BRAKE_FOLLOW_ALIGN_DEG=30.0,  # độ, xe sau lệch hướng đường đi <= 30
    BRAKE_FOLLOW_MAX_GAP=60.0,    # m, khoảng hở cản–cản tối đa
    BRAKE_FOLLOW_V_MIN=1.0,       # m/s, xe sau đang chạy
    BRAKE_FOLLOW_POST=10,         # frame (1 s) sau khi hết phanh vẫn xét
    BRAKE_FOLLOW_BACK=80.0,       # m, đường đã đi nối thẳng lùi sau điểm đầu track xe phanh
    # Pedestrian crossing (R54, R61): người đi bộ sắp / đang đi vào trước đầu một xe đang chạy, TTC <= 3 s,
    # theo đường đi thực tế của xe
    PED_MIN_SPEED=0.5,      # m/s (RefAV: dưới 0,5 m/s có thể là rung nhiễu)
    PED_MAX_SPEED=3.0,      # m/s, trên mức này nhiều khả năng là xe đạp/chạy
    PED_CW_BUFFER=1.0,      # m, biên quanh vạch qua đường; chỉ để ghi `in_crosswalk_ratio`, không là điều kiện
    PED_MERGE_GAP=10,       # gộp các đoạn xung đột của cùng một cặp cách nhau < 1 s
    PED_CONFLICT_MIN_FRAMES=5,  # >= 0,5 s
    PED_CROSS_ANGLE=45.0,   # độ, hướng đi của người đi bộ lệch hướng xe > 45 (không đi song song)
    PED_TTC=3.0,            # s, thời gian tới khi đầu xe chạm người đi bộ (FHWA SSAM 3 s)
    PED_CORRIDOR_MARGIN=1.0,  # m, hành lang trước đầu xe = bề rộng xe + 1 m mỗi bên
    PED_RADIUS=0.3,         # m
    PED_TIME_MARGIN=1.0,    # s, người đi bộ ra khỏi / vào hành lang trong 1 s quanh lúc đầu xe tới vẫn tính
    PED_VEH_V_MIN=2.0,      # m/s, xe đang chạy
    PED_ROAD_WINDOW=20,     # R60: xét người đi bộ trên lòng đường từ 2 s trước tới 2 s sau đoạn xung đột
    PED_ROAD_MIN_FRAMES=3,  # R60: ít nhất 0,3 s tâm người trong đa giác làn AV2 hoặc vạch qua đường
    PED_MAX_GAP=20.0,       # R61/R62: m, khoảng hở đầu xe – người tối đa ở frame xung đột (4.3.0: 15)
    PED_PATH_EXT=30.0,      # R61: m, đường đi thực tế của xe nối thẳng ở hai đầu track
    PED_PATH_AHEAD=80.0,    # R61: m, chỉ chiếu người lên đoạn đường đi từ đuôi xe tới 80 m phía trước
    PED_ENTRY_MARGIN=1.0,   # R61: m, người bước vào đường xe đi: lệch ngang <= nửa bề rộng xe + 1 m + bán kính
    PED_ENTRY_PRE=20, PED_ENTRY_POST=30,  # R61: frame trước / sau đoạn xung đột để tìm lúc bước vào
    PED_VEH_NET_WIN=5,      # R61: frame; xe chạy thật khi quãng dịch chuyển ±0,5 s / thời gian >= PED_VEH_V_MIN
    PED_ACTIVE_WIN=50,      # R62: frame; xe đang tham gia giao thông khi có lúc chạy thật trong ±5 s (xe dừng nhường)
    PED_PASS_GAP_MIN=10.0, PED_PASS_GAP_MAX=25.0,  # R62: m, người trong dải thân xe phía trước, cách đầu xe
                            # <= v_xe × PED_TTC kẹp trong [10; 25] m
    EDGE_FRAMES=15,         # sự kiện chạm 1,5 s đầu/cuối được gắn cờ near_edge
    # Xe ngược chiều lấn làn (R57, oncoming.py)
    OI_LANE_TYPES=("VEHICLE", "BUS"),
    OI_V_MIN=3.0,           # m/s, xe lấn làn đang chạy
    OI_BODY_DEG=45.0,       # thân xe lệch hướng chuyển động <= 45 => đi tới (không lùi)
    OI_OPP_DEG=135.0,       # mọi làn chứa xe ngược hướng chuyển động >= 135
    OI_SAME_DEG=45.0,       # làn "đúng chiều": lệch hướng chuyển động <= 45
    OI_DEPTH=1.0,           # m, đoạn có lúc tâm xe cách làn đúng chiều gần nhất >= 1 m
    OI_MIN_FRAMES=10, OI_MERGE_GAP=3,   # >= 1 s, gộp khe < 0,3 s
    OI_MIN_DIST=10.0,       # m đi trong đoạn
    OI_HEAD_ON_DEG=150.0,   # xe bị ảnh hưởng lệch hướng Actor >= 150 (đối đầu)
    OI_CORR_MARGIN=0.5,     # m, hành lang = nửa tổng bề rộng + 0,5
    OI_OTHER_V_MIN=1.0,     # m/s, xe bị ảnh hưởng đang chạy (bỏ xe đỗ)
    OI_TTC=5.0,             # s, tiếp cận bằng tổng tốc độ nên nới hơn R54
    OI_POST=10,             # frame (1 s) sau đoạn vẫn xét TTC
    OI_CONTEXT=30,          # frame (3 s) trước/sau để ghi own_lane_before/after
    # Cut-out (R58, cutout.py)
    CO_E_V_MIN=4.0,         # m/s, ego chạy lúc Actor tách
    CO_IN_D=1.2,            # m, trên đường đi của ego
    CO_ALIGN_DEG=30.0,      # độ, cùng hướng đường đi
    CO_IN_MIN=10,           # frame (1 s) Actor ở trên đường đi
    CO_EXIT_WITHIN=30,      # frame (3 s) để tách ra
    CO_OUT_MARGIN=0.3,      # m, ra khỏi đường đi khi |d| >= nửa tổng bề rộng + 0,3
    CO_MOVE=1.5, CO_MOVE_AFTER=5,   # dịch ngang >= 1,5 m sau 0,5 s
    CO_LOOK=80.0, CO_EXT=80.0,      # m
    CO_O_V_ABS=2.0, CO_O_V_REL=0.5,  # Obstacle chạy <= max(2 m/s; 0,5 v_ego)
    CO_O_WINDOW=10,         # frame (1 s) sau lúc tách để tìm Obstacle
    CO_TTC=4.0,             # s
    CO_LANE_HOPS=8,         # ego giữ làn: làn nối tiếp <= 8 bước
    CO_O_HEAD_MARGIN=0.5,   # R60: Obstacle trên hướng chạy của ego, lệch ngang <= nửa tổng bề rộng + 0,5 m
))


REQUIRED_COLS = {"track_id", "object_type", "object_category", "timestep", "position_x", "position_y",
                 "heading", "velocity_x", "velocity_y", "scenario_id", "focal_track_id", "city"}


class SceneReadError(Exception):
    """Scene không đọc được. `reason` ngắn, không chứa path (R27)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass
class SceneResult:
    scene_id: str
    city: str
    trk: pd.DataFrame
    events: list[dict]
    stats: dict = field(default_factory=dict)
    mp: dict | None = None


def config_snapshot(cfg=DETECTOR_CFG) -> dict:
    """Bản JSON-an-toàn của cấu hình (tuple → list) để lưu vào `detector_config`."""
    return json.loads(json.dumps(dict(cfg)))


def scenario_files(sdir: Path):
    sid = sdir.name
    return sdir / f"scenario_{sid}.parquet", sdir / f"log_map_archive_{sid}.json"


def load_scenario(sdir: Path):
    pq, js = scenario_files(sdir)
    if not pq.exists() or not js.exists():
        raise SceneReadError("missing_file")
    try:
        df = pd.read_parquet(pq)
        with open(js, encoding="utf-8") as f:
            m = json.load(f)
    except Exception as exc:
        raise SceneReadError(f"read_error: {type(exc).__name__}") from exc
    miss = REQUIRED_COLS - set(df.columns)
    if miss:
        raise SceneReadError(f"missing_cols: {sorted(miss)}")
    if df.empty:
        raise SceneReadError("empty_scene")
    return df, m


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def get_origin(df):
    av = df[df.track_id == "AV"]
    ref = av if len(av) else df[df.track_id == df.focal_track_id.iloc[0]]
    r = ref.iloc[(ref.timestep - 49).abs().argmin()]
    return float(r.position_x), float(r.position_y)


def smooth(v, win, poly):
    n = len(v)
    w = min(win, n if n % 2 else n - 1)
    return savgol_filter(v, w, poly) if w > poly + 1 else np.asarray(v, float)


def runs(mask, min_len, merge_gap=0):
    raw, start = [], None
    for i, b in enumerate(list(mask) + [False]):
        if b and start is None:
            start = i
        elif not b and start is not None:
            raw.append([start, i - 1])
            start = None
    merged = []
    for r in raw:                                   # gộp các đoạn cách nhau < merge_gap frame
        if merged and r[0] - merged[-1][1] - 1 < merge_gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    return [(a, b) for a, b in merged if b - a + 1 >= min_len]


def repair_speed(v, t, cfg=DETECTOR_CFG):
    # Vận tốc ngoại lai (arXiv 2308.13839): |dv/dt| quá lớn, hoặc một cụm giá trị 0 ngắn (AV2 điền 0 khi thiếu).
    # Cụm 0 dài hơn 0,5 s được coi là xe dừng thật và giữ nguyên.
    v = np.asarray(v, float).copy()
    n = len(v)
    if n < 5:
        return v, 0
    bad = np.abs(np.gradient(v, t)) > cfg["SPEED_OUTLIER_DV"]
    zero = v < 1e-3
    for a, b in runs(zero, 1):
        if b - a + 1 <= 5 and not (a == 0 and b == n - 1):
            bad[max(0, a - 3): min(n, b + 4)] = True
    if bad.all() or not bad.any():
        return v, 0
    good = ~bad
    v[bad] = np.interp(t[bad], t[good], v[good])
    return v, int(bad.sum())


def preprocess_tracks(df, origin, cfg=DETECTOR_CFG):
    ox, oy = origin
    out = []
    for tid, d in df.sort_values(["track_id", "timestep"]).groupby("track_id", sort=False):
        d = d.reset_index(drop=True)
        n = len(d)
        t = d.timestep.values.astype(float) * cfg["DT"]
        x = d.position_x.values - ox
        y = d.position_y.values - oy
        xs = smooth(x, cfg["SG_WIN"], cfg["SG_POLY"])
        ys = smooth(y, cfg["SG_WIN"], cfg["SG_POLY"])
        v_rep = np.hypot(d.velocity_x.values, d.velocity_y.values)
        v_rep, n_fix = repair_speed(v_rep, t, cfg)
        if n >= 3:
            v_pos = np.hypot(np.gradient(xs, t), np.gradient(ys, t))
        else:
            v_pos = v_rep.copy()
        v_rep_s = np.clip(smooth(v_rep, cfg["SG_WIN"], cfg["SG_POLY"]), 0, None)   # tốc độ không âm
        v_pos_s = np.clip(smooth(v_pos, cfg["SG_WIN"], cfg["SG_POLY"]), 0, None)
        a_rep = np.gradient(v_rep_s, t) if n >= 3 else np.zeros(n)
        a_pos = np.gradient(v_pos_s, t) if n >= 3 else np.zeros(n)
        edge = np.zeros(n, bool)
        edge[: cfg["TRIM"]] = True
        edge[max(n - cfg["TRIM"], 0):] = True
        a_rep[edge] = np.nan
        a_pos[edge] = np.nan
        implaus = ((a_rep < cfg["ACC_MIN"]) | (a_rep > cfg["ACC_MAX"])
                   | (a_pos < cfg["ACC_MIN"]) | (a_pos > cfg["ACC_MAX"]))
        out.append(pd.DataFrame(dict(
            scenario_id=d.scenario_id.values, track_id=tid, object_type=d.object_type.values,
            category=d.object_category.values, is_ego=(tid == "AV"),
            is_focal=(tid == d.focal_track_id.iloc[0]), timestep=d.timestep.values,
            x=xs, y=ys, x_raw=x, y_raw=y, heading=d.heading.values,
            vx=d.velocity_x.values, vy=d.velocity_y.values,
            speed_rep=v_rep_s, speed_pos=v_pos_s, accel_rep=a_rep, accel_pos=a_pos,
            accel_implausible=implaus, speed_fixed=n_fix,
        )))
    return pd.concat(out, ignore_index=True)


def pts(lst, ox, oy):
    return np.array([[p["x"] - ox, p["y"] - oy] for p in lst], float)


def build_map(m, origin):
    ox, oy = origin
    lanes = {}
    for lid, v in m["lane_segments"].items():
        left = pts(v["left_lane_boundary"], ox, oy)
        right = pts(v["right_lane_boundary"], ox, oy)

        def nb(k, v=v):
            return str(v[k]) if v[k] is not None else None

        lanes[str(lid)] = dict(
            cl=pts(v["centerline"], ox, oy), poly=MplPath(np.vstack([left, right[::-1]])),
            left=nb("left_neighbor_id"), right=nb("right_neighbor_id"),
            succ=[str(s) for s in v["successors"]], pred=[str(s) for s in v["predecessors"]],
            inter=bool(v["is_intersection"]), type=v["lane_type"], L=left, R=right,
        )
    crossings = []
    for c in m["pedestrian_crossings"].values():
        e1, e2 = pts(c["edge1"], ox, oy), pts(c["edge2"], ox, oy)
        crossings.append(MplPath(np.vstack([e1, e2[::-1]])))
    return dict(lanes=lanes, crossings=crossings)


def dist_to_polyline(p, c):
    # p: (n,2) điểm, c: (m,2) centerline -> khoảng cách nhỏ nhất và hướng đoạn gần nhất
    a, b = c[:-1], c[1:]
    ab = b - a
    l2 = np.maximum((ab ** 2).sum(1), 1e-9)
    tt = np.clip(((p[:, None, :] - a[None]) * ab[None]).sum(2) / l2[None], 0, 1)
    q = a[None] + tt[..., None] * ab[None]
    d = np.linalg.norm(p[:, None, :] - q, axis=2)
    j = d.argmin(1)
    return d[np.arange(len(p)), j], np.arctan2(ab[j, 1], ab[j, 0])


def assign_lanes(xy, heading, mp, use_heading=True):
    n = len(xy)
    best_cost = np.full(n, np.inf)
    best = np.array([None] * n, dtype=object)
    best_ang = np.full(n, np.nan)
    for lid, ln in mp["lanes"].items():
        inside = ln["poly"].contains_points(xy)
        if not inside.any():
            continue
        idx = np.where(inside)[0]
        d, ang = dist_to_polyline(xy[idx], ln["cl"])
        if use_heading:
            dang = np.abs(wrap(heading[idx] - ang))
            ok = dang < np.pi / 4
            cost = d + 2 * dang
        else:
            ok = np.ones(len(idx), bool)
            cost = d
        upd = ok & (cost < best_cost[idx])
        best_cost[idx[upd]] = cost[upd]
        best[idx[upd]] = lid
        best_ang[idx[upd]] = ang[upd]
    return best, best_ang


def near_edge(t0, t1, cfg=DETECTOR_CFG):
    return bool(t0 < cfg["EDGE_FRAMES"] or t1 > cfg["LAST_FRAME"] - cfg["EDGE_FRAMES"])


def rel_frame(px, py, hd, qx, qy):
    # toạ độ (dọc, ngang) của q trong hệ của xe tại (px,py,hd)
    dx, dy = qx - px, qy - py
    c, s = np.cos(hd), np.sin(hd)
    return dx * c + dy * s, -dx * s + dy * c


def _follower_threat(trk, d, s, e, cfg=DETECTOR_CFG):
    """R54: xe phía sau bị ảnh hưởng bởi lần phanh d[s..e] (bảng một track, thứ tự frame).

    Xe sau phải ở trên đường đã đi của xe phanh (quỹ đạo của nó, nối thẳng lùi `BRAKE_FOLLOW_BACK` m trước điểm đầu
    track), cách đường đó <= `BRAKE_FOLLOW_LAT`, cùng hướng, phía sau, khoảng hở cản–cản <= `BRAKE_FOLLOW_MAX_GAP`, và
    ở ít nhất một frame từ lúc bắt đầu phanh tới `BRAKE_FOLLOW_POST` frame sau khi hết phanh: TTC <= `BRAKE_FOLLOW_TTC`
    hoặc THW <= `BRAKE_FOLLOW_THW`. Trả dict của xe có min(TTC, THW) nhỏ nhất, hoặc None."""
    tid = d.track_id.iloc[0]
    fr_l = d.timestep.to_numpy()
    xy = d[["x", "y"]].to_numpy(float)
    h0 = float(d.heading.iloc[0])
    path = np.vstack([xy[0] - cfg["BRAKE_FOLLOW_BACK"] * np.array([np.cos(h0), np.sin(h0)]), xy])
    scum = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
    f_lo, f_hi = int(fr_l[s]), min(int(fr_l[e]) + cfg["BRAKE_FOLLOW_POST"], int(fr_l[-1]))
    dims = cfg["VEH_DIMS"]
    l_lead = dims.get(d.object_type.iloc[0], dims["vehicle"])[0]
    cand = trk[(trk.timestep >= f_lo) & (trk.timestep <= f_hi) & trk.object_type.isin(cfg["VEH_TYPES"])
               & (trk.category >= 1) & (trk.track_id != tid)]
    best = None
    for fid, g in cand.groupby("track_id"):
        g = g.sort_values("timestep")
        pos = np.searchsorted(fr_l, g.timestep.to_numpy())
        keep = (pos < len(fr_l)) & (fr_l[np.minimum(pos, len(fr_l) - 1)] == g.timestep.to_numpy())
        if not keep.any():
            continue
        g, pos = g[keep], pos[keep]
        s_lead = scum[1 + pos]
        sf, dd, tang = _project_many(path, scum, g[["x", "y"]].to_numpy(float), s_lead - cfg["BRAKE_FOLLOW_BACK"],
                                     s_lead)
        l_f = dims.get(g.object_type.iloc[0], dims["vehicle"])[0]
        gap = s_lead - sf - (l_lead + l_f) / 2
        v_f = g.speed_rep.to_numpy(float)
        v_l = d.speed_rep.to_numpy(float)[pos]
        with np.errstate(invalid="ignore", divide="ignore"):
            ok = (np.isfinite(dd) & (np.abs(dd) <= cfg["BRAKE_FOLLOW_LAT"]) & (gap > 0)
                  & (gap <= cfg["BRAKE_FOLLOW_MAX_GAP"]) & (v_f >= cfg["BRAKE_FOLLOW_V_MIN"])
                  & (np.abs(wrap(g.heading.to_numpy(float) - tang)) <= np.radians(cfg["BRAKE_FOLLOW_ALIGN_DEG"])))
            thw = np.where(ok, gap / np.maximum(v_f, 0.1), np.inf)
            closing = v_f - v_l
            ttc = np.where(ok & (closing > 0.1), gap / closing, np.inf)
        hit = (ttc <= cfg["BRAKE_FOLLOW_TTC"]) | (thw <= cfg["BRAKE_FOLLOW_THW"])
        if not hit.any():
            continue
        score = float(min(ttc.min() / cfg["BRAKE_FOLLOW_TTC"], thw.min() / cfg["BRAKE_FOLLOW_THW"]))
        if best is None or score < best["score"]:
            k = int(np.argmax(hit))
            best = dict(score=score, follower_id=str(fid), follower_min_ttc=float(ttc.min()),
                        follower_min_thw=float(thw.min()), follower_gap=float(gap[k]), follower_v=float(v_f[k]))
    return best


def detect_hard_braking(trk, cfg=DETECTOR_CFG):
    ev = []
    for tid, d in trk.groupby("track_id"):
        if d.object_type.iloc[0] not in cfg["VEH_TYPES"] or d.category.iloc[0] == 0 or len(d) < 20:
            continue
        d = d.sort_values("timestep")
        both = (d.accel_rep.values < cfg["BRAKE_THR"]) & (d.accel_pos.values < cfg["BRAKE_THR"])
        for s, e in runs(both, cfg["BRAKE_MIN_FRAMES"]):
            v0 = d.speed_rep.values[max(s - 2, 0)]
            if v0 < cfg["BRAKE_MIN_V0"]:
                continue
            if d.accel_implausible.values[s:e + 1].any():      # gia tốc ngoài [-8, 5] m/s^2 => nhiễu
                continue
            fol = _follower_threat(trk, d, s, e, cfg)            # R54: không xe sau bị ảnh hưởng => bỏ
            if fol is None:
                continue
            ev.append(dict(event_type="hard_braking", actor_id=tid, other_id=fol["follower_id"],
                           t_start=int(d.timestep.values[s]), t_end=int(d.timestep.values[e]),
                           duration=(e - s + 1) * cfg["DT"], v_start=float(v0),
                           v_end=float(d.speed_rep.values[min(e + 2, len(d) - 1)]),
                           min_accel=float(np.nanmax([np.nanmin(d.accel_rep.values[s:e + 1]),
                                                       np.nanmin(d.accel_pos.values[s:e + 1])])),
                           actor_is_ego=bool(d.is_ego.iloc[0]), follower_is_ego=fol["follower_id"] == "AV",
                           follower_min_ttc=_finite(fol["follower_min_ttc"]),
                           follower_min_thw=_finite(fol["follower_min_thw"]),
                           follower_gap=fol["follower_gap"], follower_v=fol["follower_v"]))
            m = ev[-1]["min_accel"]
            ev[-1]["severity"] = ("emergency" if m <= cfg["BRAKE_EMERGENCY"]
                                  else ("hard_0.35g" if m <= cfg["BRAKE_THR_ALT"] else "hard"))
            ev[-1]["near_edge"] = near_edge(ev[-1]["t_start"], ev[-1]["t_end"], cfg)
    return ev


def _finite(v):
    return float(v) if np.isfinite(v) else None


def _smooth_vel(g, win=5):
    """vx, vy của một track làm trơn trung bình trượt (AV2: vận tốc người đi bộ rung)."""
    return (g.vx.rolling(win, center=True, min_periods=1).mean().to_numpy(float),
            g.vy.rolling(win, center=True, min_periods=1).mean().to_numpy(float))


def _motion_dir(xy, i, step, min_len=2.0):
    """hướng chuyển động (vector đơn vị) ở điểm i của quỹ đạo, so với điểm cách >= `min_len` m (step -1 lùi, +1 tiến)"""
    j = i
    while 0 <= j + step < len(xy) and np.hypot(*(xy[j + step] - xy[i])) < min_len:
        j += step
    j += step
    if not 0 <= j < len(xy):
        return None
    v = (xy[i] - xy[j]) if step < 0 else (xy[j] - xy[i])
    n = np.hypot(*v)
    return v / n if n > 1e-6 else None


def _polyline_len(pts):
    return float(np.hypot(*np.diff(pts, axis=0).T).sum()) if len(pts) > 1 else 0.0


def _cut_polyline(pts, length):
    """đoạn đầu dài `length` m của polyline"""
    seg = np.hypot(*np.diff(pts, axis=0).T)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    k = int(np.searchsorted(cum, length))
    if k >= len(pts):
        return pts
    t = (length - cum[k - 1]) / max(seg[k - 1], 1e-9)
    return np.vstack([pts[:k], pts[k - 1] + t * (pts[k] - pts[k - 1])])


def _seg_dir(a, b):
    v = b - a
    return float(np.arctan2(v[1], v[0]))


def _lane_extension(xy, hd, mp, length, tail=20, max_off=3.5, chain_len=120.0):
    """R61: nối tiếp cuối track theo tâm làn bản đồ. Lấy làn gán được gần nhất trong `tail` frame cuối (xe rẽ có thể
    lệch khỏi đa giác làn ở vài frame cuối), nối các làn kế tiếp (nhiều làn kế tiếp thì chọn làn đổi hướng ít nhất)
    thành chuỗi dài `chain_len` m, chiếu vị trí cuối lên chuỗi (phải cách <= `max_off` m) rồi lấy `length` m từ đó;
    chuỗi hết trước thì nối thẳng phần còn lại. Không có làn -> None."""
    lanes = {k: v for k, v in (mp or {}).get("lanes", {}).items() if len(v.get("cl", ())) >= 2}
    if not lanes or len(xy) == 0:
        return None
    lid, _ = assign_lanes(xy[-tail:], hd[-tail:], {"lanes": lanes})
    lid = next((x for x in lid[::-1] if x is not None), None)
    if lid is None:
        return None
    chain, cur = lanes[lid]["cl"], lid
    for _ in range(20):
        if _polyline_len(chain) >= chain_len:
            break
        succ = [x for x in lanes[cur].get("succ", ()) if x in lanes]
        if not succ:
            break
        h_end = _seg_dir(*lanes[cur]["cl"][-2:])
        cur = min(succ, key=lambda x: abs(wrap(_seg_dir(*lanes[x]["cl"][-2:]) - h_end)))
        chain = np.vstack([chain, lanes[cur]["cl"][1:]])
    a, ab = chain[:-1], np.diff(chain, axis=0)
    t = np.clip(((xy[-1] - a) * ab).sum(1) / np.maximum((ab ** 2).sum(1), 1e-9), 0, 1)
    q = a + t[:, None] * ab
    dist = np.hypot(*(q - xy[-1]).T)
    m = int(np.argmin(dist))
    if dist[m] > max_off:
        return None
    pts = np.vstack([q[m], chain[m + 1:]])
    rest = length - _polyline_len(pts)
    if rest > 0:
        d = pts[-1] - pts[-2] if len(pts) > 1 else chain[-1] - chain[-2]
        pts = np.vstack([pts, pts[-1] + rest * d / max(np.hypot(*d), 1e-9)])
    return _cut_polyline(pts, length)


def vehicle_path(g, cfg=DETECTOR_CFG, mp=None):
    """R61: đường đi thực tế của một xe (bảng một track, thứ tự frame, vị trí đã làm trơn), nối `PED_PATH_EXT` m ở hai
    đầu: đầu track thẳng lùi theo hướng chuyển động (đứng yên thì theo heading); cuối track theo tâm làn bản đồ `mp`
    (`_lane_extension`), không có làn thì thẳng. Trả (polyline, s tích lũy, s của xe ở từng frame)."""
    xy = g[["x", "y"]].to_numpy(float)
    hd = g.heading.to_numpy(float)
    ext = cfg["PED_PATH_EXT"]
    d_start = _motion_dir(xy, 0, +1)
    if d_start is None:
        d_start = np.array([np.cos(hd[0]), np.sin(hd[0])])
    tail = _lane_extension(xy, hd, mp, ext)
    if tail is None:
        d_end = _motion_dir(xy, len(xy) - 1, -1)
        if d_end is None:
            d_end = np.array([np.cos(hd[-1]), np.sin(hd[-1])])
        tail = (xy[-1] + ext * d_end)[None]
    path = np.vstack([xy[0] - ext * d_start, xy, tail])
    scum = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(path, axis=0).T))])
    return path, scum, scum[1:len(xy) + 1]


def detect_ped_crossing(trk, mp, cfg=DETECTOR_CFG):
    """R54 (2) theo hệ đường đi thực tế của xe (R61, 4.3.0): người đi bộ sắp hoặc đang đi vào trước đầu một xe đang chạy.

    Mỗi frame, với mỗi cặp (người đi bộ đi `PED_MIN_SPEED`–`PED_MAX_SPEED`, xe chạy >= `PED_VEH_V_MIN`), người đi bộ
    chiếu lên đường đi thực tế của xe (`vehicle_path`, đoạn từ đuôi xe tới `PED_PATH_AHEAD` m phía trước): khoảng hở
    = quãng dọc đường đi từ đầu xe tới người, trong [0; `PED_MAX_GAP`]; tốc độ tiếp cận = v_xe − thành phần vận tốc
    người theo tiếp tuyến; TTC = khoảng hở / tốc độ tiếp cận <= `PED_TTC`; lúc đầu xe tới, lệch ngang dự đoán (đi thẳng
    vận tốc hiện tại) nằm trong hành lang nửa bề rộng xe + `PED_CORRIDOR_MARGIN` + bán kính, nới quãng đi trong
    `PED_TIME_MARGIN`; hướng đi lệch tiếp tuyến > `PED_CROSS_ANGLE`. Đoạn thỏa liên tục >= `PED_CONFLICT_MIN_FRAMES`
    (gộp khe < `PED_MERGE_GAP`) là ứng viên, giữ khi: (R60) có >= `PED_ROAD_MIN_FRAMES` khung trên làn AV2 / vạch qua
    đường trong ±`PED_ROAD_WINDOW` quanh đoạn; (R61) có ít nhất một khung, từ `PED_ENTRY_PRE` trước tới
    `PED_ENTRY_POST` sau đoạn, người ở trước đầu xe trên đường đi đó, lệch ngang <= nửa bề rộng + `PED_ENTRY_MARGIN`
    + bán kính. Nhiều xe cùng xung đột với một người trong thời gian chồng nhau thì giữ xe có TTC nhỏ nhất."""
    peds = trk[trk.object_type == "pedestrian"].sort_values(["track_id", "timestep"])
    vehs = trk[trk.object_type.isin(cfg["VEH_TYPES"]) & (trk.category >= 1)]
    if peds.empty or vehs.empty:
        return []
    pv = []
    for _, g in peds.groupby("track_id", sort=False):
        vx, vy = _smooth_vel(g)
        pv.append(pd.DataFrame({"pid": g.track_id.values, "f": g.timestep.values, "px": g.x.values, "py": g.y.values,
                                "pvx": vx, "pvy": vy, "psp": g.speed_rep.values}))
    pf = pd.concat(pv, ignore_index=True)
    pf = pf[(pf.psp >= cfg["PED_MIN_SPEED"]) & (pf.psp <= cfg["PED_MAX_SPEED"])]
    if pf.empty:
        return []
    dims = cfg["VEH_DIMS"]
    r = cfg["PED_RADIUS"]
    road = [ln["poly"] for ln in mp["lanes"].values()] + list(mp["crossings"])
    ped_tr = {tid: g for tid, g in peds.groupby("track_id", sort=False)}
    cands = []
    for vid, g in vehs.groupby("track_id", sort=False):
        g = g.sort_values("timestep")
        if len(g) < 2:
            continue
        veh_len, veh_wid = dims[g.object_type.iloc[0]]
        path, scum, s_v = vehicle_path(g, cfg, mp)
        fv = g.timestep.to_numpy(int)
        vt = pd.DataFrame({"f": fv, "vx_": g.x.values, "vy_": g.y.values, "v": g.speed_rep.values, "sv": s_v})
        # xe chạy thật: tốc độ đo và quãng dịch chuyển trong ±PED_VEH_NET_WIN frame (bỏ xe đỗ có vị trí nhiễu)
        xy_v = g[["x", "y"]].to_numpy(float)
        lo = np.searchsorted(fv, fv - cfg["PED_VEH_NET_WIN"])
        hi = np.searchsorted(fv, fv + cfg["PED_VEH_NET_WIN"], side="right") - 1
        span = np.maximum(fv[hi] - fv[lo], 1) * cfg["DT"]
        v_net = np.hypot(*(xy_v[hi] - xy_v[lo]).T) / span
        moving = (vt.v.to_numpy() >= cfg["PED_VEH_V_MIN"]) & (v_net >= cfg["PED_VEH_V_MIN"])
        # R62: xe đang tham gia giao thông (có lúc chạy thật trong ±PED_ACTIVE_WIN): gồm xe dừng nhường / chờ trong hàng
        run_ok = np.concatenate([[0], np.cumsum(v_net >= cfg["PED_VEH_V_MIN"])])
        active = (run_ok[np.searchsorted(fv, fv + cfg["PED_ACTIVE_WIN"], side="right")]
                  - run_ok[np.searchsorted(fv, fv - cfg["PED_ACTIVE_WIN"])]) > 0
        vt = vt.assign(moving=moving, vnet=v_net)
        pairs = pf.merge(vt[active], on="f")
        if pairs.empty:
            continue
        # lọc thô: khoảng hở dọc đường đi >= khoảng cách thẳng trừ lệch ngang tối đa có thể
        reach = max(cfg["PED_MAX_GAP"], cfg["PED_PASS_GAP_MAX"]) + veh_len / 2 + r + 15.0
        pairs = pairs[(np.hypot(pairs.px - pairs.vx_, pairs.py - pairs.vy_) <= reach).to_numpy()]
        if pairs.empty:
            continue
        sv = pairs.sv.to_numpy(float)
        s, d, tang = _project_many(path, scum, pairs[["px", "py"]].to_numpy(float), sv - veh_len,
                                   sv + cfg["PED_PATH_AHEAD"])
        c, sn = np.cos(tang), np.sin(tang)
        u = pairs.pvx.values * c + pairs.pvy.values * sn              # vận tốc người theo tiếp tuyến / pháp tuyến
        w = -pairs.pvx.values * sn + pairs.pvy.values * c
        gap = s - sv - veh_len / 2 - r
        closing = pairs.v.values - u
        hw = veh_wid / 2 + cfg["PED_CORRIDOR_MARGIN"] + r
        with np.errstate(invalid="ignore", divide="ignore"):
            ttc = np.where((gap >= 0) & (closing > 0.1), np.maximum(gap, 0) / closing, np.inf)
            lat_at = d + w * np.where(np.isfinite(ttc), ttc, 0)
            overlap = np.abs(lat_at) <= hw + np.abs(w) * cfg["PED_TIME_MARGIN"]
            ang = np.degrees(np.arctan2(np.abs(w), np.abs(u)))       # 0 = song song đường đi, 90 = vuông góc
            cross = ang > cfg["PED_CROSS_ANGLE"]
            ok = ((ttc <= cfg["PED_TTC"]) & overlap & cross & (gap <= cfg["PED_MAX_GAP"]) & pairs.moving.to_numpy())
            # R62: người đang băng qua dải thân xe phía trước đầu xe, xe đi tới chỗ đó trong PED_TTC s hoặc đang dừng
            # nhường gần đó; không cần TTC (xe đứng / người qua trước khi xe tới)
            pass_lim = np.clip(pairs.vnet.values * cfg["PED_TTC"], cfg["PED_PASS_GAP_MIN"], cfg["PED_PASS_GAP_MAX"])
            passing = (gap >= 0) & (gap <= pass_lim) & (np.abs(d) <= veh_wid / 2 + r) & cross
        pairs = pairs.assign(ttc=ttc, ang=ang, lat=d, gap=gap, passing=passing)[ok | passing]
        if pairs.empty:
            continue
        sv_of = vt.set_index("f").sv
        for pid, gp in pairs.groupby("pid", sort=False):
            fr = np.sort(gp.f.values)
            base = int(fr[0])
            mask = np.zeros(int(fr[-1]) - base + 1, bool)
            mask[fr - base] = True
            gi = gp.set_index("f")
            dped = ped_tr[pid]
            for a, b in runs(mask, cfg["PED_CONFLICT_MIN_FRAMES"], merge_gap=cfg["PED_MERGE_GAP"]):
                f0, f1 = base + a, base + b
                seg = gi.loc[(gi.index >= f0) & (gi.index <= f1)]
                k = seg.ttc.idxmin() if np.isfinite(seg.ttc).any() else seg.gap.idxmin()
                # R60: có lúc ở trên lòng đường (làn bất kỳ hoặc vạch qua đường) quanh đoạn xung đột
                dr = dped[(dped.timestep >= f0 - cfg["PED_ROAD_WINDOW"]) & (dped.timestep <= f1 + cfg["PED_ROAD_WINDOW"])]
                rxy = dr[["x", "y"]].to_numpy(float)
                on_road = np.zeros(len(rxy), bool)
                for poly in road:
                    on_road |= poly.contains_points(rxy)
                if int(on_road.sum()) < cfg["PED_ROAD_MIN_FRAMES"]:
                    continue
                # R61: có lúc ở trên đường xe sẽ đi, trước đầu xe
                de = dped[(dped.timestep >= f0 - cfg["PED_ENTRY_PRE"]) & (dped.timestep <= f1 + cfg["PED_ENTRY_POST"])]
                de = de[de.timestep.isin(sv_of.index)]
                entry_frames, entry_lat = 0, float("nan")
                if len(de):
                    sve = sv_of.loc[de.timestep.values].to_numpy(float)
                    se, dl, _ = _project_many(path, scum, de[["x", "y"]].to_numpy(float), sve,
                                              sve + cfg["PED_PATH_AHEAD"])
                    with np.errstate(invalid="ignore"):
                        ahead = (se - sve - veh_len / 2 - r) >= 0
                        inside = ahead & (np.abs(dl) <= veh_wid / 2 + cfg["PED_ENTRY_MARGIN"] + r)
                    entry_frames = int(inside.sum())
                    if ahead.any():
                        entry_lat = float(np.nanmin(np.abs(dl[ahead])))
                if entry_frames == 0:
                    continue
                dd = dped[(dped.timestep >= f0) & (dped.timestep <= f1)]
                xy = dd[["x", "y"]].to_numpy(float)
                in_cw = np.zeros(len(dd), bool)
                for cw in mp["crossings"]:
                    in_cw |= (cw.contains_points(xy) | cw.contains_points(xy, radius=cfg["PED_CW_BUFFER"])
                              | cw.contains_points(xy, radius=-cfg["PED_CW_BUFFER"]))
                cands.append(dict(event_type="pedestrian_crossing", actor_id=str(pid), other_id=str(vid),
                                  t_start=int(f0), t_end=int(f1), duration=(f1 - f0 + 1) * cfg["DT"],
                                  v_ped=float(dd.speed_rep.mean()),
                                  displacement=float(np.hypot(*(xy[-1] - xy[0]))) if len(xy) else 0.0,
                                  in_crosswalk_ratio=float(in_cw.mean()) if len(in_cw) else 0.0,
                                  on_road_frames=int(on_road.sum()),
                                  entry_frames=entry_frames, entry_lat_min=_finite(entry_lat),
                                  ped_category=int(dped.category.iloc[0]),
                                  min_ttc=_finite(seg.ttc.min()), gap_at_min_ttc=float(seg.loc[k, "gap"]),
                                  min_gap=float(seg.gap.min()),
                                  pass_frames=int(seg.passing.sum()),
                                  pass_gap_min=_finite(seg.gap[seg.passing].min()) if seg.passing.any() else None,
                                  v_vehicle=float(seg.loc[k, "v"]), crossing_angle=float(seg.ang.median()),
                                  vehicle_is_ego=str(vid) == "AV", near_edge=near_edge(int(f0), int(f1), cfg)))
    ev = []
    # mỗi người đi bộ: xe gần chạm nhất khi chồng thời gian (xe dừng nhường không có TTC: xếp sau, theo khoảng hở)
    for e in sorted(cands, key=lambda e: (e["min_ttc"] if e["min_ttc"] is not None else np.inf, e["min_gap"])):
        if any(o["actor_id"] == e["actor_id"] and o["t_start"] <= e["t_end"] and e["t_start"] <= o["t_end"] for o in ev):
            continue
        ev.append(e)
    return sorted(ev, key=lambda e: (e["t_start"], e["actor_id"]))


def process_scenario(sdir: Path, cfg=DETECTOR_CFG, event_types: Iterable[str] = EVENT_TYPES, *,
                     lane_filter: bool = True) -> SceneResult:
    """Đọc một thư mục scenario AV2, chuẩn hóa và chạy các detector của `event_types`.

    Thứ tự event giống bản gốc: cut-in → hard braking → pedestrian crossing; rồi oncoming intrusion → cut-out (4.1.0).
    `lane_filter=False` (lượt nới lỏng cho ML, R25a): cut-in và cut-out không lọc theo làn bản đồ.
    """
    wanted = set(event_types)
    df, m = load_scenario(sdir)
    sid = sdir.name
    origin = get_origin(df)
    trk = preprocess_tracks(df, origin, cfg)
    trk["track_id"] = trk.track_id.astype(str)
    mp = build_map(m, origin)
    lanes = ()
    if lane_filter:
        # R43: theo đường đi thực tế; R54: làn bản đồ chỉ dùng để bỏ ca xe chen không đổi làn
        lanes = (lambda xy, hd: assign_lanes(xy, hd, mp)[0], {k: v["succ"] for k, v in mp["lanes"].items()})
    events = []
    if "cut_in" in wanted:
        events += detect_cut_ins_path(trk, cfg, *lanes)
    if "hard_braking" in wanted:
        events += detect_hard_braking(trk, cfg)
    if "pedestrian_crossing" in wanted:
        events += detect_ped_crossing(trk, mp, cfg)
    if "oncoming_intrusion" in wanted:                 # R57
        events += detect_oncoming_intrusion(trk, mp, cfg)
    if "cut_out" in wanted:                            # R58
        events += detect_cut_out(trk, mp, cfg, *lanes)
    city = str(df.city.iloc[0])
    for e in events:
        e["scenario_id"] = sid
        e["city"] = city
    return SceneResult(scene_id=sid, city=city, trk=trk, events=events,
                       stats=dict(n_tracks=int(df.track_id.nunique())), mp=mp)
