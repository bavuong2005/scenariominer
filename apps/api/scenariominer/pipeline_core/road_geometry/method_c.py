"""Hướng C: chuyển bản đồ AV2 quanh sự kiện sang OpenDRIVE (road có nhiều laneSection + junction).

- Vùng: làn AV2 cách mọi điểm quỹ đạo (Ego, Actor, xe nền) ≤ 35 m.
- Hành lang: làn không thuộc giao lộ được gom theo láng giềng cùng chiều (trái/phải) và theo nối tiếp
  không rẽ nhánh. Mỗi hành lang thành một road: đường tham chiếu là centerline của chuỗi làn nối tiếp dài
  nhất (paramPoly3), cắt `laneSection` tại mọi điểm một làn bắt đầu/kết thúc (và tối đa 10 m một section).
  Mép trái mỗi làn giữ đúng vị trí: `laneOffset` = mép trái làn trái nhất, độ rộng = khoảng cách giữa các
  mép trái liên tiếp, cả hai là đa thức bậc 3 (Hermite: giá trị và độ dốc khớp hai đầu section). Nhờ vậy hai
  làn kề nhau dù lệch đầu vẫn chung road, đổi làn được. Một làn thật chỉ có một đoạn AV2 trong mỗi section;
  làn tách đôi trong road nối sang làn có tâm gần nhất.
- Làn giao lộ → connecting road một làn; các làn giao lộ chồng nhau hoặc chung road vào/ra gom một junction.
  Tách/nhập ngoài giao lộ → junction phụ; trường hợp không biểu diễn được thì nối rút gọn sang nhánh chính.
- Xe khớp làn: `LanePosition` + `AssignRouteAction` theo chuỗi road trong log + profile tốc độ; mỗi lần chuỗi
  làn trong log chuyển ngang sang làn kề trong cùng road → `RelativeLaneChangeAction` với thời điểm và thời
  lượng khớp trên log. Làn log đi khác làn nối của route (đổi làn kéo qua giao lộ, rẽ rộng) → thêm
  `RelativeLaneChangeAction` khớp theo vị trí ngang liên tục qua các road; lệnh phải bắt đầu ở road thường
  (esmini bỏ qua lệnh bắt đầu trong connecting road) nhưng được giữ khi xe đi qua giao lộ. Người đi bộ, xe không
  khớp làn và xe bắt đầu giữa giao lộ lệch hướng làn nối > 15°: `FollowTrajectoryAction` theo đường đi log.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scenariogeneration import xosc

from scenariominer.pipeline_core import detect
from scenariominer.pipeline_core.logical import _speed_profile, series, wrap
from scenariominer.pipeline_core.xosc_gen import _car, _ped, sim_trigger

from .common import (
    OUT_DIR,
    HermiteRef,
    entity_tracks,
    geometry_xml,
    load_cases,
    load_scene,
    logical_for,
    map_payload,
    metrics,
    resample,
    simulate,
    straight_baseline_dev,
)
from .method_b import STEP, Builder, lin, path_points

ROAD_FILE = "road.xodr"
REGION_M = 35.0
SNAP_M = 1.5             # gộp điểm cắt section gần nhau hơn mức này
CHAIN_MAX = 6            # số làn giao lộ nối tiếp tối đa trong một connecting road
S_END_M = 0.01           # LanePosition cách hai đầu road ít nhất chừng này: .xodr ghi hình học làm tròn 4 chữ số,
                         # esmini tính chiều dài road ngắn hơn `ref.length` vài 1e-5 m và báo "Invalid s value"
SECTION_MAX_M = 10.0     # section dài hơn thì cắt thêm (độ rộng/laneOffset bậc 3 trong section)
DERIV_M = 1.0            # bước sai phân để lấy đạo hàm mép làn theo s
LC_WINDOW = 50           # khung (5 s) mỗi phía quanh lúc log đổi nhãn làn
LC_DUR = (1.0, 8.0)      # thời lượng đổi làn được phép (s)
JUNCTION_HEADING_DEG = 15.0   # xe bắt đầu trong giao lộ lệch hướng làn nối hơn mức này: đi theo đường đi log
COVER_MIN = 0.7          # tỉ lệ centerline chiếu được lên đường tham chiếu để làn thuộc road
W_MIN, W_MAX = 0.02, 13.0   # làn mới tách ra bắt đầu từ bề rộng ~0
# bản c2: tốc độ xe lấy từ vị trí log, đổi làn kích theo quãng đường đã đi
POS_STEP = 0.3           # bước nút của profile tốc độ (s)
POS_SMOOTH = 0.3         # trọng số làm trơn (sai phân bậc 2 của tốc độ ở các nút)
STILL_M, STILL_V = 1.5, 0.5   # dịch ròng < 1,5 m và speed_rep < 0,5 m/s: xe đứng yên, vị trí chỉ là nhiễu
OFFROAD_MIN_S = 1.0         # xe ra ngoài mọi làn cùng chiều tới hết log ít nhất chừng này giây thì đoạn đó theo vị trí log
OFFROAD_LEAD_S = 0.5        # chuyển sang vị trí log sớm chừng này trước khung đầu tiên ngoài làn
TIMED_LEAD_S = 0.05         # kích quỹ đạo có mốc thời gian sớm chừng này (bù trễ kích + bước esmini)
REV_M = 1.0                 # quãng đường dọc tụt quá chừng này: xe lùi
EXTEND_MARGIN_M = 20.0      # road cụt nối dài thêm chừng này sau điểm log xa nhất
SNAP_EDGE_M = 3.0           # làn giao lộ chồng vào road kề tối đa chừng này thì cắt tại ranh road
STAGGER_M = 5.0             # làn road thường đi ra road khác kết thúc so le trước cuối road tới chừng này: kéo tới cuối
ABSORB_TURN_DEG = 20.0      # làn giao lộ gộp vào hành lang chỉ khi gần như đi thẳng (đổi hướng < chừng này)
STAGGER_FWD_M = 8.0         # so le tới chừng này: kéo tới cuối nếu làn sau nó đi tiếp qua cuối road (không rẽ ngang ra);
                            # `_snap_ends` cắt làn giao lộ sau nó tại cuối road cùng ngưỡng
START_MARGIN_M = 3.0     # đổi làn qua giao lộ: log phải ở road thường có làn đích trong ±3 m quanh điểm bắt đầu
PED_EVERY, PED_MIN_GAP = 0.3, 0.3   # c2: điểm đường đi người đi bộ (s, m)


def odometer(tr: dict) -> np.ndarray:
    """Quãng đường cộng dồn theo log (m) mỗi khung: dịch chuyển chiếu lên hướng thân xe.

    Có dấu: nhiễu vị trí khi xe đứng yên tự triệt tiêu, xe lùi làm giá trị giảm.
    """
    x, y, h = (np.asarray(tr[k], float) for k in ("x", "y", "h"))
    ds = np.diff(x) * np.cos(h[:-1]) + np.diff(y) * np.sin(h[:-1])
    return np.r_[0.0, np.cumsum(ds)]


def _fit_speed(t: np.ndarray, s: np.ndarray, knots: np.ndarray, smooth: float = 0.0):
    """Tốc độ tại các nút (tuyến tính giữa nút) sao cho tích phân khớp quãng đường `s` tại các thời điểm `t`.

    Bình phương tối thiểu, `smooth` > 0 thêm phạt sai phân bậc 2 (nút cách đều). Trả (tốc độ ≥ 0, sai số quãng
    đường lớn nhất).
    """
    n, t_end = len(knots), float(t[-1])
    fine = np.linspace(0.0, t_end, int(round(t_end / 0.01)) + 1)
    phi = np.array([np.interp(fine, knots, np.eye(n)[k]) for k in range(n)]).T          # hàm mũ (hat)
    cum = np.vstack([np.zeros(n), np.cumsum((phi[1:] + phi[:-1]) / 2 * np.diff(fine)[:, None], axis=0)])
    mat = np.array([np.interp(t, fine, cum[:, k]) for k in range(n)]).T                    # ∫0^t φ_k
    rows, rhs = [mat], [s]
    if smooth > 0 and n > 2:
        d2 = np.zeros((n - 2, n))
        for i in range(n - 2):
            d2[i, i:i + 3] = (1.0, -2.0, 1.0)
        rows.append(smooth * d2)
        rhs.append(np.zeros(n - 2))
    v = np.clip(np.linalg.lstsq(np.vstack(rows), np.concatenate(rhs), rcond=None)[0], 0.0, None)
    return v, float(np.abs(mat @ v - s).max())


def pos_profile(tr: dict, step: float = POS_STEP) -> list[list[float]]:
    """Profile tốc độ (t, v) tuyến tính từng đoạn sao cho tích phân khớp quãng đường log (bình phương tối thiểu).

    Thay `speed_rep` lấy mẫu 1 s: vận tốc AV2 không khớp vị trí AV2 (rõ nhất ~0,8 s đầu scene), esmini bám vận
    tốc nên lệch dọc không bù lại. Tốc độ âm (xe lùi) kẹp về 0.
    """
    t = np.asarray(tr["t"], float) - tr["t"][0]
    s = odometer(tr)
    t_end = float(t[-1])
    if t_end <= 0 or (abs(s[-1]) < STILL_M and np.nanmax(tr["v"]) < STILL_V):
        return [[0.0, 0.0], [round(t_end, 2), 0.0]]
    knots = np.linspace(0.0, t_end, max(2, int(round(t_end / step)) + 1))
    v, _ = _fit_speed(t, s, knots, POS_SMOOTH)
    return [[round(float(a), 2), round(float(b), 3)] for a, b in zip(knots, v)]


def path_progress(pts, tr: dict) -> np.ndarray:
    """Tiến độ (m) dọc polyline `pts` (điểm của FollowTrajectoryAction) tại mỗi khung log, không giảm.

    Chiếu mỗi vị trí log lên polyline, chỉ xét đoạn quanh tiến độ khung trước (−0,5 m … +3 m) để không nhảy sang
    nhánh khác khi đường đi vòng lại gần chính nó.
    """
    xy = np.array([p[:2] for p in pts], float)
    seg = np.diff(xy, axis=0)
    seg_len = np.hypot(*seg.T)
    cum = np.r_[0.0, np.cumsum(seg_len)]
    out, prev = [], 0.0
    for x, y in zip(tr["x"], tr["y"]):
        rel = np.array([x, y]) - xy[:-1]
        u = np.clip((rel * seg).sum(1) / np.maximum(seg_len ** 2, 1e-9), 0, 1)
        s_all = cum[:-1] + u * seg_len
        d = np.hypot(*(rel - u[:, None] * seg).T)
        ok = (s_all >= prev - 0.5) & (s_all <= prev + 3.0)
        k = int(np.argmin(np.where(ok, d, np.inf))) if ok.any() else int(np.argmin(d))
        prev = max(prev, float(s_all[k]))
        out.append(prev)
    return np.asarray(out)


def path_profile(tr: dict, pts, step: float = POS_STEP) -> list[list[float]]:
    """Profile tốc độ khớp tiến độ dọc polyline mà esmini bám (người đi bộ, `FollowTrajectoryAction`)."""
    t = np.asarray(tr["t"], float) - tr["t"][0]
    s = path_progress(pts, tr)
    knots = np.linspace(0.0, float(t[-1]), max(2, int(round(t[-1] / step)) + 1))
    v, _ = _fit_speed(t, s, knots, POS_SMOOTH)
    return [[round(float(a), 2), round(float(x), 3)] for a, x in zip(knots, v)]


def braking_profile(tr: dict, window: tuple[float, float], step: float = POS_STEP):
    """Mô hình 3 pha của xe phanh gấp, khớp quãng đường log.

    Trong cửa sổ sự kiện `window` (s): tốc độ tuyến tính qua 3 pha (trước phanh, phanh, sau phanh); mốc chuyển
    pha (bước 0,1 s, mỗi pha ≥ 0,2 s) và tốc độ ở 4 mốc chọn bằng bình phương tối thiểu theo quãng đường log, thay
    cho tốc độ lấy tại đúng hai đầu sự kiện từ `speed_rep`. Ngoài cửa sổ (bản chạy cả log): nút mỗi `step` s.
    Trả (profile, dict tham số 3 pha).
    """
    t = np.asarray(tr["t"], float) - tr["t"][0]
    s = odometer(tr)
    t_end = float(t[-1])
    w0, w1 = max(window[0], 0.0), min(window[1], t_end)
    outside = [k for k in np.arange(0.0, t_end + 1e-9, step) if k < w0 - step / 2 or k > w1 + step / 2]
    if outside and t_end - outside[-1] > 1e-6 and outside[-1] > w1:
        outside.append(t_end)
    best = None
    for a in np.arange(w0 + 0.2, w1 - 0.4 + 1e-9, 0.1):
        for b in np.arange(a + 0.2, w1 - 0.2 + 1e-9, 0.1):
            knots = np.array(sorted(set(np.round(outside + [w0, a, b, w1], 3))))
            v, err = _fit_speed(t, s, knots)
            if best is None or err < best[0]:
                best = (err, knots, v, a, b)
    err, knots, v, a, b = best
    vk = dict(zip(np.round(knots, 3), v))
    phases = dict(t_brake=round(float(a), 2), t_brake_end=round(float(b), 2),
                  v_start=round(float(vk[round(w0, 3)]), 2), v_brake=round(float(vk[round(a, 3)]), 2),
                  v_after=round(float(vk[round(b, 3)]), 2), v_end=round(float(vk[round(w1, 3)]), 2),
                  decel=round(float((vk[round(a, 3)] - vk[round(b, 3)]) / (b - a)), 2), fit_err_m=round(err, 3))
    return [[round(float(k), 2), round(float(x), 3)] for k, x in zip(knots, v)], phases


def reverse_start(tr: dict, drop: float = REV_M):
    """Chỉ số khung xe bắt đầu lùi (đỉnh quãng đường dọc hướng xe mà sau đó tụt > `drop` m), None nếu không lùi."""
    od = odometer(tr)
    peak = np.maximum.accumulate(od)
    bad = np.flatnonzero(peak - od > drop)
    return int(np.argmax(od[:bad[0] + 1])) if len(bad) else None


def offroad_start(tr: dict, mp: dict, min_s: float = OFFROAD_MIN_S):
    """Chỉ số khung xe rời hẳn làn cùng chiều (tâm xe không nằm trong đa giác làn AV2 nào lệch hướng xe < 45°) và
    như vậy tới hết log ít nhất `min_s` giây (rẽ băng qua làn ngược chiều lên vỉa hè, vào lối xe, bãi đỗ, lấn sang
    làn ngược chiều tới hết log); None nếu không. esmini chỉ cho xe đi dọc road theo làn cùng chiều: bám làn với độ
    lệch lớn thì xe vẫn chạy dọc road chứ không rẽ ra, nên đoạn này đi theo vị trí log có mốc thời gian
    (`timed_path_event`)."""
    labels, _ = detect.assign_lanes(np.c_[tr["x"], tr["y"]], np.asarray(tr["h"]), mp)
    out = [lab is None for lab in labels]
    if not out or not out[-1]:
        return None
    i = len(out) - 1
    while i > 0 and out[i - 1]:
        i -= 1
    if i == 0 or tr["t"][-1] - tr["t"][i] < min_s:
        return None
    # xe chéo ra khỏi làn từ trước khung đầu tiên ngoài làn; esmini tính tốc độ dọc road nên đã đi trước log, chuyển
    # sớm `OFFROAD_LEAD_S` giây để cú nhảy lúc chuyển nhỏ
    t = np.asarray(tr["t"], float)
    return max(int(np.searchsorted(t, t[i] - OFFROAD_LEAD_S)), 1)


def timed_path_event(b: Builder, name: str, tr: dict, i0: int):
    """Từ khung `i0` tới hết log: FollowTrajectoryAction theo vị trí log có mốc thời gian (xe lùi / đỗ xe, không bám
    làn được). Kích theo thời gian mô phỏng ở khung `i0`."""
    t = np.asarray(tr["t"], float) - tr["t"][0]
    times, pos, last = [], [], None
    for i in range(i0, len(t)):
        x, y = float(tr["x"][i]), float(tr["y"][i])
        if last is not None and np.hypot(x - last[0], y - last[1]) < 0.05 and i != len(t) - 1:
            continue
        times.append(round(float(t[i] - t[i0]), 3))
        pos.append(xosc.WorldPosition(x, y, 0, float(tr["h"][i])))
        last = (x, y)
    traj = xosc.Trajectory(f"{name}_timed", False)
    traj.add_shape(xosc.Polyline(times, pos))
    e = xosc.Event(f"{name}_timed", xosc.Priority.override)
    # điều kiện "lớn hơn" kích ở bước sau mốc và quỹ đạo tính giờ từ bước kế tiếp: kích sớm TIMED_LEAD_S để vị trí
    # không trễ log
    e.add_trigger(sim_trigger(f"t_{name}_timed", max(float(t[i0]) - TIMED_LEAD_S, 0.0)))
    e.add_action(f"{name}_timed", xosc.FollowTrajectoryAction(traj, xosc.FollowingMode.position,
                                                               xosc.ReferenceContext.relative, 1, 0))
    b.events.append((name, e))
    return round(float(t[i0]), 2)


def distance_trigger(name: str, entity: str, tr: dict):
    """Trigger theo quãng đường xe đã đi trong esmini, bằng quãng đường log tới thời điểm `t`."""
    t = np.asarray(tr["t"], float) - tr["t"][0]
    od = np.maximum.accumulate(odometer(tr))            # đồng hồ esmini không giảm

    def make(tname, at):
        d = float(np.interp(at, t, od))
        return xosc.EntityTrigger(tname, 0, xosc.ConditionEdge.none, xosc.TraveledDistanceCondition(round(d, 2)), entity), d
    return make


def _abcd(c):
    return f'a="{c[0]:.5f}" b="{c[1]:.6e}" c="{c[2]:.6e}" d="{c[3]:.6e}"'


class Section:
    def __init__(self, s0, s1, lanes):
        self.s0, self.s1, self.lanes = s0, s1, lanes      # lanes: AV2 id, trái → phải
        self.off = (0.0, 0.0, 0.0, 0.0)                    # laneOffset a, b, c, d
        self.widths = []                                    # [(a, b, c, d)] mỗi làn

    def lane_id(self, av2):
        return -(self.lanes.index(av2) + 1) if av2 in self.lanes else None

    def edges(self, s):
        """t của các mép làn (mép trái làn 1, ..., mép phải làn cuối) tại s (mảng hoặc số)."""
        ds = np.asarray(s) - self.s0
        t = _poly(self.off, ds)
        out = [t]
        for w in self.widths:
            t = t - _poly(w, ds)
            out.append(t)
        return out


def _poly(c, ds):
    return c[0] + c[1] * ds + c[2] * ds ** 2 + c[3] * ds ** 3


def _hermite(f0, d0, f1, d1, length):
    """Hệ số bậc 3 (a, b, c, d) đi qua f0, f1 với đạo hàm d0, d1 ở hai đầu đoạn dài `length`."""
    m = (f1 - f0) / length
    return (f0, d0, (3 * m - 2 * d0 - d1) / length, (d0 + d1 - 2 * m) / length ** 2)


class Road:
    def __init__(self, rid, junction=-1):
        self.id, self.junction = rid, junction
        self.sections: list[Section] = []
        self.span = {}                                      # AV2 id → (s0, s1) trong road
        self.pred = self.succ = None                        # (kiểu, id, contactPoint)
        self.lane_pred, self.lane_succ = {}, {}             # lane id ở section đầu/cuối → lane id road kề

    def section_at(self, s):
        for i, sec in enumerate(self.sections):
            if s < sec.s1 or i == len(self.sections) - 1:
                return i, sec

    def start_lanes(self):
        return self.sections[0].lanes

    def end_lanes(self):
        return self.sections[-1].lanes


def _projected(ref, pts):
    st = np.array([ref.project(x, y)[:2] for x, y in pts])
    order = np.argsort(st[:, 0])
    return st[order]


class Network:
    def __init__(self, mp, tracks, extend=False):
        pts = np.vstack([np.c_[tr["x"], tr["y"]] for tr in tracks.values()])
        lanes = {}
        for lid, ln in mp["lanes"].items():
            cl = resample(ln["cl"], 1.0)
            if len(cl) < 2:
                continue
            d = np.hypot(cl[:, None, 0] - pts[None, :, 0], cl[:, None, 1] - pts[None, :, 1]).min()
            if d <= REGION_M:
                lanes[lid] = dict(ln, cl=cl, Lr=resample(ln["L"], 1.0), Rr=resample(ln["R"], 1.0))
        self.mp, self.lanes = mp, lanes
        # làn xe đạp AV2 mà xe trong log đi qua (thường trong giao lộ, làn xe đạp chồng lên làn xe): ghi kiểu
        # driving. esmini chỉ cho xe đi tiếp sang section/road sau theo làn driving; xe đặt trên làn biking báo
        # "MoveAlongS: Prevent move ... to opposite directed lane 0" và đứng lại
        self.vehicle_lanes = set()
        for tr in tracks.values():
            if tr.get("kind") == "car":
                self.vehicle_lanes |= set(detect.assign_lanes(np.c_[tr["x"], tr["y"]], np.asarray(tr["h"]), mp)[0])
        self.roads, self.lane_road = [], {}
        self.lane_roads = {}               # AV2 id → mọi road chứa làn (làn giao lộ chung nhiều đường đi: nhiều road)
        self.unlinked = self.mid_exits = 0
        self._corridors()
        self._junction_roads()
        self._merge_junctions()
        self._promote()
        self._merge_junctions()
        self._link_all(keep_dangling=extend)
        self.extended = self._extend_dead_ends(tracks) if extend else {}

    # ---------------------------------------------------------------- corridors
    def _succ(self, k):
        return [m for m in self.lanes[k]["succ"] if m in self.lanes]

    def _pred(self, k):
        return [m for m in self.lanes[k]["pred"] if m in self.lanes]

    def _same_dir(self, a, b):
        ha = np.arctan2(*(self.lanes[a]["cl"][-1] - self.lanes[a]["cl"][0])[::-1])
        hb = np.arctan2(*(self.lanes[b]["cl"][-1] - self.lanes[b]["cl"][0])[::-1])
        return abs(wrap(ha - hb)) < np.radians(45)

    @staticmethod
    def _heading_at(cl, i):
        d = cl[1] - cl[0] if i == 0 else cl[-1] - cl[-2]
        return float(np.arctan2(d[1], d[0]))

    def _group(self, free):
        parent = {k: k for k in free}

        def find(k):
            while parent[k] != k:
                parent[k] = parent[parent[k]]
                k = parent[k]
            return k

        for k in free:
            for side in ("left", "right"):
                m = self.lanes[k][side]
                if m in parent and self._same_dir(k, m):
                    parent[find(m)] = find(k)
            s = self._succ(k)
            if len(s) == 1 and s[0] in parent and self._pred(s[0]) == [k]:
                parent[find(s[0])] = find(k)
        return find

    def _corridors(self):
        free = [k for k in self.lanes if not self.lanes[k]["inter"]]
        find = self._group(free)
        # làn giao lộ đi thẳng nối hai làn thường của cùng một hành lang (AV2: giao lộ nhỏ cắt ngang một phần đường,
        # làn bên này đánh dấu giao lộ còn làn bên kia là làn thường): gộp vào hành lang. Để là connecting road thì
        # road đi xuyên qua mất làn giữa đường, xe đi thẳng ở làn đó bị esmini đẩy sang làn bên cạnh
        absorb = []
        for k, ln in self.lanes.items():
            if not ln["inter"]:
                continue
            ps = [m for m in self._pred(k) if not self.lanes[m]["inter"]]
            ss = [m for m in self._succ(k) if not self.lanes[m]["inter"]]
            # làn trước còn tách sang một làn thường khác (hoặc làn sau còn nhận từ một làn thường khác): không gộp,
            # road đổi hình ở chỗ tách làm route esmini qua giao lộ bên cạnh hỏng. Làn rẽ giao lộ bên cạnh thì được.
            if (len(ps) == 1 and len(ss) == 1 and len(self._pred(k)) == 1 and len(self._succ(k)) == 1
                    and all(self.lanes[m]["inter"] for m in self._succ(ps[0]) if m != k)
                    and all(self.lanes[m]["inter"] for m in self._pred(ss[0]) if m != k)
                    and find(ps[0]) == find(ss[0]) and self._same_dir(ps[0], ss[0]) and self._same_dir(k, ps[0])
                    and abs(wrap(self._heading_at(ln["cl"], 0) - self._heading_at(ln["cl"], -1))) < np.radians(ABSORB_TURN_DEG)):
                absorb.append(k)
        for k in absorb:
            self.lanes[k] = dict(self.lanes[k], inter=False)
        if absorb:
            free += absorb
            find = self._group(free)
        groups = {}
        for k in free:
            groups.setdefault(find(k), []).append(k)
        for members in groups.values():
            rest = self._build_corridor(set(members))
            for k in rest:                   # làn không chiếu được lên đường tham chiếu: road riêng
                s = self._succ(k)
                if len(s) == 1 and self.lanes[s[0]]["inter"] and self._pred(s[0]) == [k]:
                    # đoạn làn ngắn thò quá cuối hành lang, nối thẳng vào một làn giao lộ: gộp vào connecting road
                    # của làn đó (`_junction_roads`); để thành road riêng thì `_promote` đưa nó vào junction và
                    # connecting road nối connecting road, esmini không tìm được hướng route
                    self.lanes[k] = dict(self.lanes[k], inter=True)
                    continue
                self._build_corridor({k})

    def _spine(self, members):
        """Chuỗi làn nối tiếp dài nhất trong hành lang."""
        memo = {}

        def best(k):
            if k not in memo:
                length = float(np.hypot(*np.diff(self.lanes[k]["cl"], axis=0).T).sum())
                tails = [best(m) for m in self._succ(k) if m in members]
                tail = max(tails, key=lambda x: x[0]) if tails else (0.0, [])
                memo[k] = (length + tail[0], [k] + tail[1])
            return memo[k]

        starts = [k for k in members if not any(p in members for p in self._pred(k))] or list(members)
        return max((best(k) for k in starts), key=lambda x: x[0])[1]

    def _build_corridor(self, members, junction=-1, chain=False):
        """`chain`: chuỗi làn giao lộ nối tiếp; giữ ranh giữa các làn làm ranh section (kể cả đoạn ngắn hơn
        `SNAP_M`) để section đầu/cuối là làn đầu/cuối chuỗi, nối được với road trước/sau."""
        spine = self._spine(members)
        cl = np.vstack([self.lanes[k]["cl"] for k in spine])
        ref = HermiteRef(cl)
        length = ref.length
        info, rest = {}, []
        for k in members:
            st = _projected(ref, self.lanes[k]["cl"])
            ok = (st[:, 0] >= -0.5) & (st[:, 0] <= length + 0.5) & (np.abs(st[:, 1]) < 15)
            if k not in spine and ok.mean() < COVER_MIN:
                rest.append(k)
                continue
            info[k] = dict(s0=max(0.0, float(st[0, 0])), s1=min(length, float(st[-1, 0])),
                           left=_projected(ref, self.lanes[k]["Lr"]), right=_projected(ref, self.lanes[k]["Rr"]))
        span = {k: (info[k]["s0"], info[k]["s1"]) for k in info}
        if junction < 0:
            # làn đi tiếp ra ngoài road (thường vào giao lộ) mà kết thúc so le cách cuối road ≤ STAGGER_M: coi như
            # chạy tới cuối road để có mặt ở section cuối. OpenDRIVE chỉ nối road ở đầu/cuối; thiếu làn này ở section
            # cuối thì connecting road sau nó không có connection (laneLink từ section cuối của road vào), esmini
            # không tìm được hướng route (làn giao lộ đã được cắt tại ranh road trong `_snap_ends`). Không kéo đầu
            # làn bắt đầu so le: đổi số làn ở section đầu làm hỏng lane link của connecting road vào road
            # Làn so le STAGGER_M–STAGGER_FWD_M: chỉ kéo khi làn sau nó chạy tiếp qua cuối road; làn rẽ ngang ra từ
            # giữa đoạn (làn rẽ phải ngắn) mà kéo thẳng tới cuối thì xe đi thêm chừng ấy mét rồi mới rẽ
            ex, ey, eh = ref.at(length)

            def goes_past_end(k):
                return any(m in self.lanes and float(((self.lanes[m]["cl"][:, 0] - ex) * np.cos(eh)
                                                      + (self.lanes[m]["cl"][:, 1] - ey) * np.sin(eh)).max()) > 0.5
                           for m in self._succ(k) if m not in members)

            for k in info:
                gap = length - info[k]["s1"]
                if any(m not in members for m in self._succ(k)) and (
                        gap <= STAGGER_M or (gap <= STAGGER_FWD_M and goes_past_end(k))):
                    info[k]["s1"] = length
        cuts = sorted({0.0, length} | {v for k in info for v in (info[k]["s0"], info[k]["s1"])})
        snapped = [0.0]
        for c in cuts[1:]:
            if c - snapped[-1] >= SNAP_M:
                snapped.append(c)
        if len(snapped) < 2:             # road ngắn hơn khoảng gộp: một section
            snapped = [0.0, length]
        snapped[-1] = length
        if chain:
            snapped = sorted(set(snapped) | {info[k]["s1"] for k in info if any(m in info for m in self._succ(k))
                                             and 0.05 < info[k]["s1"] < length - 0.05})
        bps = [snapped[0]]
        for c in snapped[1:]:
            n = int(np.ceil((c - bps[-1]) / SECTION_MAX_M))
            bps += list(np.linspace(bps[-1], c, n + 1)[1:])
        r = Road(len(self.roads) + 1, junction)
        r.ref = ref

        def tl(k, s, side):
            arr = info[k][side]
            return float(np.interp(s, arr[:, 0], arr[:, 1]))

        def dtl(k, s, side):
            """Đạo hàm theo s của mép làn (sai phân trong phạm vi làn; ngoài phạm vi np.interp giữ hằng)."""
            arr = info[k][side]
            a, b = max(s - DERIV_M, arr[0, 0]), min(s + DERIV_M, arr[-1, 0])
            return (tl(k, b, side) - tl(k, a, side)) / (b - a) if b - a > 0.2 else 0.0

        def edge_fn(k, nxt):
            """Mép phải của làn k = mép trái làn kế bên phải (nếu có), không thì mép phải của chính k."""
            return (lambda s: tl(nxt, s, "left"), lambda s: dtl(nxt, s, "left")) if nxt else \
                   (lambda s: tl(k, s, "right"), lambda s: dtl(k, s, "right"))

        for s0, s1 in zip(bps[:-1], bps[1:]):
            mid = (s0 + s1) / 2
            here = [k for k in info if info[k]["s0"] - SNAP_M / 2 <= mid <= info[k]["s1"] + SNAP_M / 2]
            # một làn thật chỉ một đoạn AV2 trong section: hai đoạn nối tiếp cùng có mặt (ranh đoạn của các làn kề
            # nhau lệch nhau) thì giữ đoạn ở phía của `mid` so với ranh giữa hai đoạn
            drop = set()
            for k in here:
                for m in self._succ(k):
                    if m in here:
                        drop.add(m if mid < (info[k]["s1"] + info[m]["s0"]) / 2 else k)
            here = [k for k in here if k not in drop]
            if not here:                      # khoảng trống: giữ làn có đoạn gần nhất để road liền
                here = [min(info, key=lambda k: min(abs(info[k]["s0"] - mid), abs(info[k]["s1"] - mid)))]
            here.sort(key=lambda k: -tl(k, mid, "left"))
            sec = Section(s0, s1, here)
            seg = max(s1 - s0, 1e-3)
            sec.off = _hermite(tl(here[0], s0, "left"), dtl(here[0], s0, "left"),
                               tl(here[0], s1, "left"), dtl(here[0], s1, "left"), seg)
            ds = np.linspace(0.0, seg, 11)
            for i, k in enumerate(here):
                right, dright = edge_fn(k, here[i + 1] if i + 1 < len(here) else None)
                w0, w1 = tl(k, s0, "left") - right(s0), tl(k, s1, "left") - right(s1)
                d0, d1 = dtl(k, s0, "left") - dright(s0), dtl(k, s1, "left") - dright(s1)
                # kẹp bề rộng; giữ độ dốc nếu nó đưa bề rộng vào khoảng hợp lệ (làn mới tách ra rộng dần)
                if not (W_MIN <= w0 <= W_MAX):
                    w0, d0 = float(np.clip(w0, W_MIN, W_MAX)), (d0 if (w0 < W_MIN) == (d0 > 0) else 0.0)
                if not (W_MIN <= w1 <= W_MAX):
                    w1, d1 = float(np.clip(w1, W_MIN, W_MAX)), (d1 if (w1 > W_MAX) == (d1 > 0) else 0.0)
                c = _hermite(w0, d0, w1, d1, seg)
                if _poly(c, ds).min() < W_MIN or _poly(c, ds).max() > W_MAX:     # bậc 3 vọt: về tuyến tính
                    c = (w0, (w1 - w0) / seg, 0.0, 0.0)
                sec.widths.append(c)
            r.sections.append(sec)
        for k in info:
            if any(k in sec.lanes for sec in r.sections):
                r.span[k] = span[k]
                self.lane_road[k] = r
                self.lane_roads.setdefault(k, []).append(r)
            else:
                rest.append(k)
        self.roads.append(r)
        return rest

    def _junction_roads(self):
        inter = [k for k in self.lanes if self.lanes[k]["inter"]]
        jp = {k: k for k in inter}

        def jfind(k):
            while jp[k] != k:
                jp[k] = jp[jp[k]]
                k = jp[k]
            return k

        for i, a in enumerate(inter):
            for b in inter[i + 1:]:
                if self.lanes[a]["poly"].contains_points(self.lanes[b]["cl"]).any() or \
                        self.lanes[b]["poly"].contains_points(self.lanes[a]["cl"]).any() or \
                        set(self.lanes[a]["pred"]) & set(self.lanes[b]["pred"]) or \
                        set(self.lanes[a]["succ"]) & set(self.lanes[b]["succ"]):
                    jp[jfind(b)] = jfind(a)
        # làn giao lộ nối tiếp làn giao lộ: mỗi đường đi qua chuỗi (từ làn không có làn giao lộ trước tới làn không
        # có làn giao lộ sau) thành một connecting road; làn chung của nhiều đường đi (rẽ nhánh/nhập) được dựng lặp
        # trong mỗi road. esmini 3.11 chỉ tìm được hướng route qua connecting road có connection từ road thường;
        # connecting road nối connecting road thì báo "Invalid waypoint ... can't find direction wrt previous wp"
        isucc = {k: [m for m in self._succ(k) if m in jp] for k in inter}
        for a in inter:
            for m in isucc[a]:
                jp[jfind(m)] = jfind(a)
        paths = []

        def walk(path):
            nxt = [m for m in isucc[path[-1]] if m not in path]
            if not nxt or len(path) >= CHAIN_MAX:
                paths.append(path)
                return
            for m in nxt:
                walk(path + [m])

        has_pred = {m for k in inter for m in isucc[k]}
        for k in inter:
            if k not in has_pred:
                walk([k])
        covered = {k for p in paths for k in p}
        paths += [[k] for k in inter if k not in covered]          # vòng kín (không gặp trong AV2): làn riêng
        for k in inter:
            self._snap_ends(k)
        jid, single = {}, set()
        for path in paths:
            j = jid.setdefault(jfind(path[0]), len(jid) + 1)
            for k in self._build_corridor(set(path), junction=j, chain=len(path) > 1):
                if k not in single:
                    single.add(k)
                    self._build_corridor({k}, junction=j)
        self.n_junctions = len(jid)

    def _extend_dead_ends(self, tracks) -> dict:
        """Road cụt ở mép vùng bản đồ đã cắt.

        Road thường không có road sau mà xe trong log còn chạy quá cuối: nối dài thẳng thêm một section bề rộng/độ
        lệch không đổi, đủ cho điểm log xa nhất + `EXTEND_MARGIN_M`. esmini dừng xe ở cuối road cụt.

        Connecting road (trong junction) không có road sau: thêm một road thường thẳng nối sau nó (`_stub`), luôn
        làm kể cả khi log không chạy quá cuối. Connecting road cụt làm esmini 3.11 segfault khi waypoint cuối của
        route nằm trên nó, và xe vào giao lộ không theo route có thể được esmini cho đi vào nó rồi báo "Failed to
        find road at other end of the connecting road". Connecting road không có road trước (làn giao lộ bắt đầu ở
        mép vùng bản đồ): thêm road thường thẳng trước nó và connection từ road đó; thiếu connection thì esmini
        không tìm được hướng route của xe xuất phát trên connecting road ("Invalid waypoint ... can't find
        direction")."""
        out = {}

        def need(x0, y0, h, edges, sign):
            far = 0.0
            for tr in tracks.values():
                x, y = np.asarray(tr["x"], float), np.asarray(tr["y"], float)
                along = sign * ((x - x0) * np.cos(h) + (y - y0) * np.sin(h))
                across = sign * (-(x - x0) * np.sin(h) + (y - y0) * np.cos(h))
                m = (along > 0) & (along < 150) & (across <= edges[0] + 1.0) & (across >= edges[-1] - 1.0)
                if m.any():
                    far = max(far, float(along[m].max()))
            return far

        for r in list(self.roads):
            if r.junction > 0 and not r.pred:
                x, y, h = r.ref.at(0.0)
                ext = need(x, y, h, r.sections[0].edges(0.0), -1.0) + EXTEND_MARGIN_M
                self._stub(r, False, ext)
                out[f"{r.id}_start"] = round(ext, 1)
            if r.succ:
                continue
            last = r.sections[-1]
            ex, ey, eh = r.ref.at(r.ref.length)
            far = need(ex, ey, eh, last.edges(r.ref.length), 1.0)
            if r.junction > 0:
                ext = far + EXTEND_MARGIN_M
                self._stub(r, True, ext)
                out[r.id] = round(ext, 1)
                continue
            if far <= 0:
                continue
            ext = far + EXTEND_MARGIN_M
            s0 = r.ref.length
            sec = Section(s0, s0 + ext, list(last.lanes))
            ds = s0 - last.s0
            sec.off = (float(_poly(last.off, ds)), 0.0, 0.0, 0.0)
            sec.widths = [(float(_poly(w, ds)), 0.0, 0.0, 0.0) for w in last.widths]
            last.s1 = s0
            r.ref.extend(ext)
            r.sections.append(sec)
            out[r.id] = round(ext, 1)
        return out

    def _stub(self, r, at_end: bool, ext: float):
        """Road thường thẳng dài `ext` nối sau cuối (`at_end`) / trước đầu connecting road `r`: cùng làn, bề rộng và
        độ lệch không đổi bằng giá trị ở đầu đó của `r`."""
        sec = r.sections[-1] if at_end else r.sections[0]
        s = r.ref.length if at_end else 0.0
        x, y, h = r.ref.at(s)
        p, d = np.array([x, y]), np.array([np.cos(h), np.sin(h)])
        t = Road(max(q.id for q in self.roads) + 1)
        t.ref = HermiteRef(np.array([p, p + ext * d]) if at_end else np.array([p - ext * d, p]))
        new = Section(0.0, t.ref.length, list(sec.lanes))
        ds = s - sec.s0
        new.off = (float(_poly(sec.off, ds)), 0.0, 0.0, 0.0)
        new.widths = [(float(_poly(w, ds)), 0.0, 0.0, 0.0) for w in sec.widths]
        t.sections = [new]
        ids = [(-(i + 1), -(i + 1)) for i in range(len(sec.lanes))]
        if at_end:
            r.succ, r.lane_succ = ("road", t.id, "start"), dict(ids)
            t.pred = ("junction", r.junction, None)
        else:
            r.pred, r.lane_pred = ("road", t.id, "end"), dict(ids)
            t.succ = ("junction", r.junction, None)
            self.connections.setdefault(r.junction, []).append((t.id, r.id, "start", ids))
        self.roads.append(t)
        self.by_id[t.id] = t
        return t

    def _snap_ends(self, k):
        """Cắt làn giao lộ `k` tại ranh road thường kề (s = 0 của road sau, s = cuối của road trước).

        AV2 cho các làn của một road bắt đầu/kết thúc so le (lệch tới ~1 m) trong khi OpenDRIVE nối connecting road vào
        đúng s = 0 / s = cuối của road; làn giao lộ chạy chồng vào road kề thì esmini đặt xe lùi/vượt đúng đoạn chồng."""
        ln = self.lanes[k]
        for side in ("succ", "pred"):
            for m in (self._succ(k) if side == "succ" else self._pred(k)):
                r = self.lane_road.get(m)
                if r is None or r.junction > 0:
                    continue
                s0, s1 = r.span[m]
                at = 0.0 if side == "succ" else r.ref.length
                # phía road trước: làn của road đã được kéo tới cuối road nếu so le ≤ STAGGER_M, hoặc ≤ STAGGER_FWD_M khi
                # làn giao lộ chạy qua cuối road (`_build_corridor`), nên cắt cùng ngưỡng; không thì đoạn kéo dài chồng
                # lên làn giao lộ. Làn giao lộ rẽ ngang không cắt ngang cuối road nên `cut` giữ nguyên
                limit = SNAP_EDGE_M if side == "succ" else max(SNAP_EDGE_M, STAGGER_FWD_M)
                if not (0.05 < (s0 if side == "succ" else r.ref.length - s1) <= limit):
                    continue
                ex, ey, eh = r.ref.at(at)
                sign = 1.0 if side == "succ" else -1.0          # giữ phần ở trước s = 0 / sau s = cuối

                def cut(pts):
                    d = sign * ((pts[:, 0] - ex) * np.cos(eh) + (pts[:, 1] - ey) * np.sin(eh))
                    keep = d <= 0
                    if keep.all() or keep.sum() < 2 or (keep[:-1] & ~keep[1:]).sum() + (~keep[:-1] & keep[1:]).sum() != 1:
                        return pts
                    i = int(np.flatnonzero(keep[:-1] != keep[1:])[0])
                    q = pts[i] + (pts[i + 1] - pts[i]) * (d[i] / (d[i] - d[i + 1]))
                    return np.vstack([pts[:i + 1], q]) if side == "succ" else np.vstack([q, pts[i + 1:]])
                ln = dict(ln, cl=cut(ln["cl"]), Lr=cut(ln["Lr"]), Rr=cut(ln["Rr"]))
                break
        self.lanes[k] = ln

    # ---------------------------------------------------------------- topology
    def _roads_at(self, m, side):
        """Road nối tới làn AV2 `m` từ phía `side`: làn giao lộ thuộc nhiều connecting road thì mọi road bắt đầu
        (side succ) / kết thúc (side pred) bằng `m`."""
        rs = self.lane_roads.get(m, [])
        if len(rs) <= 1:
            return rs
        return [t for t in rs if m in (t.sections[0] if side == "succ" else t.sections[-1]).lanes] or [self.lane_road[m]]

    def road_for(self, lid, seen=()):
        """Road chứa làn AV2 `lid`; làn giao lộ thuộc nhiều connecting road: road chứa nhiều làn trong `seen` (các
        làn xe đi qua theo log) nhất."""
        rs = self.lane_roads.get(lid) or [self.lane_road[lid]]
        return max(rs, key=lambda t: sum(k in t.span for k in seen)) if len(rs) > 1 else rs[0]

    def _ends(self, r, side):
        """[(lane id ở section đầu/cuối, AV2 kế tiếp ngoài road, road chứa làn AV2 đó)]."""
        sec = r.sections[-1] if side == "succ" else r.sections[0]
        out = []
        for k in sec.lanes:
            for m in (self._succ(k) if side == "succ" else self._pred(k)):
                for t in self._roads_at(m, side):
                    if t is not r:
                        out.append((sec.lane_id(k), m, t))
        return out

    def _adjacent(self, r, side):
        return {t.id: t for _, _, t in self._ends(r, side)}

    def _promote(self):
        """Tách/nhập ngoài ngã tư: road nhánh (chỉ một road phía trước) thành connecting road của junction phụ.

        Không nâng road mà phía sau nó có connecting road (thường là làn giao lộ của ngã tư kế tiếp): connecting road
        nối thẳng connecting road thì esmini 3.11 báo "Invalid waypoint ... can't find direction wrt previous wp" cho
        route đi qua (cả của xe nền) và bỏ Run event theo R55. Để road thường, phía có nhiều road nối chỉ giữ một."""
        def feeds_junction(t):
            return any(u.junction > 0 for u in self._adjacent(t, "succ").values())

        nj = max([r.junction for r in self.roads] + [0])
        for r in self.roads:
            if r.junction > 0:
                continue
            succ = self._adjacent(r, "succ")
            if len(succ) < 2:
                continue
            free = [t for t in succ.values() if t.junction < 0 and set(self._adjacent(t, "pred")) == {r.id}
                    and not feeds_junction(t)]
            joined = {t.junction for t in succ.values() if t.junction > 0}
            if len(free) + sum(t.junction > 0 for t in succ.values()) != len(succ) or len(joined) > 1:
                continue
            if joined:
                j = joined.pop()
            else:
                nj += 1
                j = nj
            for t in free:
                t.junction = j
        for r in self.roads:
            if r.junction > 0:
                continue
            pred = self._adjacent(r, "pred")
            if len(pred) > 1 and not feeds_junction(r) and all(
                    q.junction < 0 and set(self._adjacent(q, "succ")) == {r.id} for q in pred.values()):
                nj += 1
                r.junction = nj

    def _merge_junctions(self):
        parent = {r.junction: r.junction for r in self.roads if r.junction > 0}

        def find(j):
            while parent[j] != j:
                parent[j] = parent[parent[j]]
                j = parent[j]
            return j

        for r in self.roads:
            if r.junction > 0:
                continue
            for side in ("succ", "pred"):
                js = sorted({t.junction for t in self._adjacent(r, side).values() if t.junction > 0})
                for j in js[1:]:
                    parent[find(j)] = find(js[0])
        for r in self.roads:
            if r.junction > 0:
                r.junction = find(r.junction)

    def _link_all(self, keep_dangling=False):
        """`keep_dangling`: junction không có connection vì mọi connecting road của nó không có road trước (làn giao lộ
        bắt đầu ở mép vùng bản đồ đã cắt) thì giữ, `_extend_dead_ends` thêm road thường trước mỗi road và connection.
        Giải tán junction đó thì các làn thành road thường song song cùng nối vào một road nhiều làn, mà OpenDRIVE chỉ
        ghi được một road trước: route của xe xuất phát trên các road còn lại báo "can't find direction"."""
        while True:
            self._link()
            empty = {r.junction for r in self.roads if r.junction > 0} - set(self.connections)
            if keep_dangling:
                empty = {j for j in empty if any(r.pred for r in self.roads if r.junction == j)}
            if not empty:
                break
            for r in self.roads:
                if r.junction in empty:
                    r.junction = -1
        self.n_junctions = len(self.connections)
        # làn rẽ ra giữa road (không ở section cuối): OpenDRIVE chỉ nối ở đầu/cuối road
        self.mid_exits = sum(1 for r in self.roads for k in r.span if k not in r.sections[-1].lanes
                             and any(m in self.lane_road and self.lane_road[m] is not r for m in self._succ(k)))

    def _target_lane(self, t, m, contact):
        sec = t.sections[0] if contact == "start" else t.sections[-1]
        return sec.lane_id(m)

    @staticmethod
    def _lane_center_xy(r, lane, at_end):
        """Tọa độ tâm làn `lane` (id OpenDRIVE) ở đầu (`at_end` False) hoặc cuối road `r`."""
        sec = r.sections[-1] if at_end else r.sections[0]
        s = r.ref.length if at_end else 0.0
        e = sec.edges(s)
        i = -lane - 1
        t = (e[i] + e[i + 1]) / 2
        x, y, h = r.ref.at(s)
        return np.array([x - t * np.sin(h), y + t * np.cos(h)])

    def _one_per_lane(self, r, side, links, t, contact):
        """Làn AV2 tách/nhập ở ranh road: một làn có nhiều làn kế tiếp trong cùng road `t`. OpenDRIVE (và esmini) chỉ
        theo một: giữ làn có tâm gần tâm làn nguồn nhất ở ranh. Lấy bừa (bản cũ giữ liên kết ghi sau cùng) có thể chọn
        làn mọc từ bề rộng ~0 ở mép, tâm làn nhảy vài mét và xe bám log bị giật ngang khi qua ranh."""
        by = {}
        for a, b in links:
            by.setdefault(a, []).append(b)
        out = []
        for a, bs in by.items():
            if len(set(bs)) > 1:
                ca = self._lane_center_xy(r, a, side == "succ")
                bs = [min(set(bs), key=lambda b: float(np.hypot(*(self._lane_center_xy(t, b, contact == "end") - ca))))]
            out.append((a, bs[0]))
        return out

    def _link(self):
        self.connections = {}
        self.unlinked = 0
        self.by_id = {r.id: r for r in self.roads}
        for r in self.roads:
            r.pred = r.succ = None
            r.lane_pred, r.lane_succ = {}, {}
        for r in self.roads:
            for side in ("succ", "pred"):
                ends = self._ends(r, side)
                if not ends:
                    continue
                contact = "start" if side == "succ" else "end"
                roads = {t.id: t for _, _, t in ends}
                representable = len(roads) == 1 or (
                    r.junction < 0 and all(t.junction > 0 for t in roads.values())
                    and len({t.junction for t in roads.values()}) == 1)
                if not representable:
                    # OpenDRIVE chỉ ghi được một road, hoặc một junction (road thường), ở mỗi đầu. Phương án: từng road,
                    # hoặc cả nhóm connecting road cùng junction. Giữ phương án chứa nhiều làn mà xe trong log đi qua
                    # nhất (route của xe đi qua liên kết này); hòa thì như trước 2026-12-07: một road, nhiều liên kết
                    # làn nhất, rồi hướng gần hướng road nhất
                    h_end = r.ref.at(r.ref.length if side == "succ" else 0.0)[2]

                    def turn(t):
                        return abs(wrap(t.ref.at(0.0 if side == "succ" else t.ref.length)[2] - h_end))

                    options = [{rid} for rid in roads]
                    if r.junction < 0:
                        for j in {t.junction for t in roads.values() if t.junction > 0}:
                            group = {rid for rid, t in roads.items() if t.junction == j}
                            if len(group) > 1:
                                options.append(group)
                    keep = max(options, key=lambda o: (
                        sum(t.id in o and m in self.vehicle_lanes for _, m, t in ends), len(o) == 1,
                        sum(t.id in o for _, _, t in ends), -min(turn(roads[rid]) for rid in o)))
                    ends = [e for e in ends if e[2].id in keep]
                    roads = {rid: roads[rid] for rid in keep}
                    self.unlinked += 1
                links = [(lid, self._target_lane(t, m, contact)) for lid, m, t in ends]
                links = [(a, b) for a, b in links if b is not None]
                if len(roads) == 1:
                    tgt = next(iter(roads.values()))
                    links = self._one_per_lane(r, side, links, tgt, contact)
                    link = ("road", tgt.id, contact)
                    if r.junction < 0 and tgt.junction > 0:
                        link = ("junction", tgt.junction, None)
                        if side == "succ":
                            self.connections.setdefault(tgt.junction, []).append((r.id, tgt.id, "start", links))
                    setattr(r, side, link)
                    setattr(r, "lane_" + side, dict(links))
                else:
                    j = next(iter(roads.values())).junction
                    setattr(r, side, ("junction", j, None))
                    if side == "succ":
                        for t in roads.values():
                            ll = [(lid, self._target_lane(t, m, "start")) for lid, m, u in ends if u is t]
                            ll = self._one_per_lane(r, side, [(a, b) for a, b in ll if b is not None], t, "start")
                            self.connections.setdefault(j, []).append((r.id, t.id, "start", ll))

    def successors(self, r):
        if not r.succ:
            return set()
        kind, eid, _ = r.succ
        if kind == "road":                 # nối rút gọn không có lane link: route không đi qua được
            return {eid} if r.lane_succ else set()
        return {con for inc, con, _, links in self.connections.get(eid, []) if inc == r.id and links}

    def reachable(self, a, b, depth=4):
        frontier, seen = {a}, {a}
        for _ in range(depth):
            frontier = {n for f in frontier for n in self.successors(self.by_id[f])} - seen
            if b in frontier:
                return True
            seen |= frontier
        return False

    def route(self, seq):
        """Chuỗi road dài nhất (bắt đầu ở road đầu) mà road sau đi tới được từ road trước theo liên kết."""
        best = [None] * len(seq)
        best[0] = [0]
        for i in range(1, len(seq)):
            for j in range(i):
                if best[j] and self.reachable(seq[j][0].id, seq[i][0].id):
                    cand = best[j] + [i]
                    if best[i] is None or len(cand) > len(best[i]):
                        best[i] = cand
        chain = [seq[i] for i in max((b for b in best if b), key=lambda b: (len(b), b[-1]))]
        # làn nối chồng nhau trong giao lộ: lấy làn nối khớp làn ra của road trước và làn vào của road sau
        for i in range(1, len(chain) - 1):
            r, (p, _, _, p_exit), (n, n_entry, _, _) = chain[i][0], chain[i - 1], chain[i + 1]
            if r.junction < 0:
                continue
            cands = [c for c in self.roads if c.junction == r.junction and c.pred and c.succ
                     and c.pred[1] == p.id and c.succ[1] == n.id and c.lane_succ]
            if cands:
                c = max(cands, key=lambda c: (c.lane_pred.get(-1) == p_exit) + 2 * (c.lane_succ.get(-1) == n_entry)
                        + (c is r) * 0.5)
                chain[i] = (c, -1, c.ref.length / 2, -1)
        return chain

    # ---------------------------------------------------------------- output
    def write(self, path: Path):
        out = ['<?xml version="1.0" encoding="UTF-8"?>', "<OpenDRIVE>",
               '  <header revMajor="1" revMinor="5" name="av2_region" version="1.00"/>']
        for r in self.roads:
            link = []
            for tag, val in (("predecessor", r.pred), ("successor", r.succ)):
                if val:
                    kind, eid, cp = val
                    link.append(f'<{tag} elementType="{kind}" elementId="{eid}"' + (f' contactPoint="{cp}"' if cp else "") + "/>")
            offsets, sections = [], []
            n = len(r.sections)
            for si, sec in enumerate(r.sections):
                offsets.append(f'<laneOffset s="{sec.s0:.4f}" {_abcd(sec.off)}/>')
                lanes = []
                for i, (w, k) in enumerate(zip(sec.widths, sec.lanes)):
                    lid = -(i + 1)
                    ll = ""
                    if si > 0:
                        prev = r.sections[si - 1]
                        p = prev.lane_id(k) or self._nearest(prev, sec, k, self._pred(k))
                        if p:
                            ll += f'<predecessor id="{p}"/>'
                    elif lid in r.lane_pred:
                        ll += f'<predecessor id="{r.lane_pred[lid]}"/>'
                    if si < n - 1:
                        nxt = r.sections[si + 1]
                        q = nxt.lane_id(k) or self._nearest(nxt, sec, k, self._succ(k))
                        if q:
                            ll += f'<successor id="{q}"/>'
                    elif lid in r.lane_succ:
                        ll += f'<successor id="{r.lane_succ[lid]}"/>'
                    kind = "biking" if self.lanes[k]["type"] == "BIKE" and k not in self.vehicle_lanes else "driving"
                    mark = "solid" if i == len(sec.lanes) - 1 else "broken"
                    lanes.append(f'<lane id="{lid}" type="{kind}" level="false"><link>{ll}</link>'
                                 f'<width sOffset="0" {_abcd(w)}/>'
                                 f'<roadMark sOffset="0" type="{mark}" weight="standard" color="standard" width="0.12"/></lane>')
                sections.append(f'<laneSection s="{sec.s0:.4f}"><center><lane id="0" type="none" level="false"/></center>'
                                f'<right>{"".join(lanes)}</right></laneSection>')
            out.append(
                f'  <road name="r{r.id}" length="{r.ref.length:.4f}" id="{r.id}" junction="{r.junction}">'
                f'<link>{"".join(link)}</link><type s="0" type="town"/><planView>{geometry_xml(r.ref)}</planView>'
                f'<elevationProfile/><lateralProfile/><lanes>{"".join(offsets)}{"".join(sections)}</lanes></road>')
        for j in sorted(self.connections):
            conns = []
            for n, (inc, con, cp, links) in enumerate(self.connections.get(j, [])):
                ll = "".join(f'<laneLink from="{a}" to="{b}"/>' for a, b in links)
                conns.append(f'<connection id="{n}" incomingRoad="{inc}" connectingRoad="{con}" contactPoint="{cp}">{ll}</connection>')
            out.append(f'  <junction id="{j}" name="j{j}">{"".join(conns)}</junction>')
        out.append("</OpenDRIVE>")
        path.write_text("\n".join(out), encoding="utf-8")

    def route_waypoint(self, r, lane: int, s: float, s_in: float, s_out: float) -> tuple[int, float]:
        """Waypoint route trên road `r` mà xe đi qua đoạn [s_in, s_out]: (lane id, s) hợp lệ ở mọi laneSection của đoạn.

        esmini 3.11 giữ waypoint là đích hiện tại suốt lúc xe còn trên road đó và tra lane id của nó ở laneSection xe đang
        đứng, không đi theo liên kết làn giữa các laneSection. Làn mọc/kết thúc phía trong làm số làn phía ngoài bị đánh
        lại (−2 thành −4, −3 thành −2), nên waypoint lấy ở một section khác làm esmini báo "Lane id … does not exist"
        mỗi bước. Lần làn vật lý của waypoint qua mọi section theo đúng liên kết đã ghi trong .xodr (làn bắt đầu/kết
        thúc giữa road: làn gần tâm nhất ở ranh), rồi chọn section gần nhất mà số làn của nó có ở mọi section của đoạn.
        Không có section như vậy thì giữ nguyên."""
        i, sec = r.section_at(s)
        if not -len(sec.lanes) <= lane <= -1:
            return lane, s
        n = len(r.sections)
        ids = {i: lane}
        for step, rng in ((-1, range(i - 1, -1, -1)), (1, range(i + 1, n))):
            k, cur = sec.lanes[-lane - 1], sec
            for j in rng:
                other = r.sections[j]
                links = self._pred(k) if step < 0 else self._succ(k)
                q = other.lane_id(k) or self._nearest(other, cur, k, links) or self._nearest(other, cur, k, list(other.lanes))
                k, cur, ids[j] = other.lanes[-q - 1], other, q
        lo, hi = sorted((r.section_at(max(s_in, 0.0))[0], r.section_at(min(s_out, r.ref.length))[0]))
        n_min = min(len(r.sections[j].lanes) for j in range(lo, hi + 1))
        ok = [j for j in range(lo, hi + 1) if -ids[j] <= n_min]
        if not ok or i in ok:
            return lane, s
        j = min(ok, key=lambda j: abs(j - i))
        a, b = max(r.sections[j].s0, s_in), min(r.sections[j].s1, s_out)
        return ids[j], (a + b) / 2 if b > a else (r.sections[j].s0 + r.sections[j].s1) / 2

    @staticmethod
    def _nearest(other, sec, k, cands):
        """Làn kề (trước/sau) của k trong section `other`: trong các làn nối, lấy làn có tâm gần tâm k nhất ở ranh."""
        cands = [m for m in cands if m in other.lanes]
        if not cands:
            return None
        s = other.s0 if other.s0 >= sec.s1 - 1e-6 else other.s1
        here, there = sec.edges(s), other.edges(s)
        i = sec.lanes.index(k)
        ck = (here[i] + here[i + 1]) / 2
        best = min(cands, key=lambda m: abs((there[other.lanes.index(m)] + there[other.lanes.index(m) + 1]) / 2 - ck))
        return other.lane_id(best)

    def lane_polys(self):
        polys = []
        for r in self.roads:
            for sec in r.sections:
                ss = np.linspace(sec.s0, sec.s1, max(2, int((sec.s1 - sec.s0) / 1.0) + 1))
                xyh = np.array([r.ref.at(s) for s in ss])
                edges = sec.edges(ss)
                for i in range(len(sec.lanes)):
                    def pts(t):
                        return np.c_[xyh[:, 0] - t * np.sin(xyh[:, 2]), xyh[:, 1] + t * np.cos(xyh[:, 2])]
                    polys.append(dict(poly=np.round(np.vstack([pts(edges[i]), pts(edges[i + 1])[::-1]]), 2).tolist(),
                                      inter=r.junction > 0))
        return polys

    # ---------------------------------------------------------------- placement
    def match(self, x, y, h):
        lane, _ = detect.assign_lanes(np.array([[x, y]]), np.array([h]), self.mp)
        return lane[0] if lane[0] in self.lane_road else None

    def lane_position(self, x, y, lid, seen=()):
        """(road, lane id, s, offset so với tâm làn) của điểm thuộc làn AV2 `lid` (`seen`: xem `road_for`)."""
        r = self.road_for(lid, seen)
        s, t, _ = r.ref.project(x, y)
        s = min(max(s, S_END_M), r.ref.length - S_END_M)
        _, sec = r.section_at(s)
        edges = sec.edges(s)
        centers = [(edges[i] + edges[i + 1]) / 2 for i in range(len(sec.lanes))]
        i = sec.lanes.index(lid) if lid in sec.lanes else int(np.argmin([abs(t - c) for c in centers]))
        return r, -(i + 1), s, float(t - centers[i])

    def lane_sequence(self, track):
        """[(frame, AV2 lane)] liên tiếp khác nhau theo log."""
        lanes, _ = detect.assign_lanes(np.c_[track["x"], track["y"]], np.asarray(track["h"]), self.mp)
        seq = []
        for i, lid in enumerate(lanes):
            if lid in self.lane_road and (not seq or seq[-1][1] != lid):
                seq.append((i, lid))
        return seq

    def road_sequence(self, track):
        """[(road, id làn lúc vào, s giữa làn vào, id làn lúc ra)] theo log."""
        out = []
        lseq = self.lane_sequence(track)
        seen = {lid for _, lid in lseq}
        for _, lid in lseq:
            r = self.road_for(lid, seen)
            s0, s1 = r.span[lid]
            _, sec = r.section_at((s0 + s1) / 2)
            lane = sec.lane_id(lid) or -1
            if not out or out[-1][0] is not r:
                out.append((r, lane, (s0 + s1) / 2, lane))
            else:
                out[-1] = out[-1][:3] + (lane,)
        return out

    def lateral_changes(self, track):
        """Các lần chuyển ngang sang làn kề trong cùng road: [(frame, AV2 trước, AV2 sau, road)]."""
        seq = self.lane_sequence(track)
        out = []
        for (_, a), (j, b) in zip(seq[:-1], seq[1:]):
            r = self.lane_road[a]
            if self.lane_road[b] is r and b not in self._succ(a) and a not in self._succ(b):
                if self.lanes[a]["left"] == b or self.lanes[a]["right"] == b or self._near(a, b):
                    out.append((j, a, b, r))
        return out

    def _near(self, a, b):
        r = self.lane_road[a]
        s = (max(r.span[a][0], r.span[b][0]) + min(r.span[a][1], r.span[b][1])) / 2
        _, sec = r.section_at(s)
        return a in sec.lanes and b in sec.lanes and abs(sec.lanes.index(a) - sec.lanes.index(b)) == 1


def _fit_sinusoid(t, frac, k):
    """Khớp đường đổi làn sin của esmini vào tỉ lệ ngang log (bình phương tối thiểu).

    Mô hình: giữ tỉ lệ ban đầu f0 tới t_start, rồi f0 + (1 − f0)·(1 − cos πx)/2 với x = (t − t_start)/dur.
    t_start chọn trong các khung của cửa sổ tới lúc log đổi nhãn làn (khung k); log có thể đã đổi làn một
    phần trước cửa sổ (f0 > 0) hoặc chưa xong khi cửa sổ kết thúc. Trả (t_start, dur, chỉ số khung bắt đầu).
    """
    ok = ~np.isnan(frac)
    t, f = t[ok], np.clip(frac[ok], -0.3, 1.3)
    k = int(min(max(ok[:k + 1].sum() - 1, 0), len(t) - 1))
    best = (np.inf, 0, LC_DUR[0])
    for i0 in range(k + 1):
        f0 = min(f[i0], 0.9)
        for dur in np.arange(LC_DUR[0], LC_DUR[1] + 1e-9, 0.1):
            x = np.clip((t - t[i0]) / dur, 0.0, 1.0)
            err = float(((f0 + (1 - f0) * (1 - np.cos(np.pi * x)) / 2 - f) ** 2).sum())
            if err < best[0]:
                best = (err, i0, dur)
    _, i0, dur = best
    i_all = int(np.flatnonzero(ok)[i0])
    return max(float(t[i0]), 0.05), float(dur), i_all


def _add_trigger(e, tname, t_start, trigger):
    """Trigger theo thời gian (bản c) hoặc theo quãng đường đã đi (bản c2, `trigger` từ `distance_trigger`)."""
    if trigger is None:
        e.add_trigger(sim_trigger(tname, t_start))
        return {}
    trg, d = trigger(tname, t_start)
    e.add_trigger(trg)
    return dict(at_m=round(d, 1))


def lane_change_events(b: Builder, net: Network, name: str, tr: dict, trigger=None) -> list[dict]:
    """Mỗi lần log chuyển ngang sang làn kề trong cùng road → RelativeLaneChangeAction.

    Vị trí ngang (tỉ lệ giữa tâm làn cũ và tâm làn mới) trên các khung trong ±5 s mà xe còn ở cùng road;
    thời điểm bắt đầu và thời lượng khớp đường sin bằng bình phương tối thiểu (`_fit_sinusoid`). Số làn dịch
    tính ở section lúc bắt đầu.
    """
    changes = net.lateral_changes(tr)
    if not changes:
        return []
    lanes, _ = detect.assign_lanes(np.c_[tr["x"], tr["y"]], np.asarray(tr["h"]), net.mp)
    out = []
    for n, (j, a, bb, r) in enumerate(changes):
        # chỉ các khung liền mạch quanh j mà xe đang ở road r (khung ở road khác chiếu lên r vô nghĩa)
        on_r = [lid in r.span for lid in lanes]
        lo = j
        while lo > max(0, j - LC_WINDOW) and on_r[lo - 1]:
            lo -= 1
        hi = j
        while hi < min(len(tr["t"]) - 1, j + LC_WINDOW) and on_r[hi + 1]:
            hi += 1
        idx = np.arange(lo, hi + 1)
        # tỉ lệ ngang giữa tâm làn a (0) và tâm làn bb (1); tâm hai làn liên tục kể cả khi laneOffset của
        # road nhảy ở ranh section (làn bên cạnh bắt đầu/kết thúc)
        ca, cb = _projected(r.ref, net.lanes[a]["cl"]), _projected(r.ref, net.lanes[bb]["cl"])
        frac = []
        for i in idx:
            s, t, _ = r.ref.project(tr["x"][i], tr["y"][i])
            ta, tb = np.interp(s, ca[:, 0], ca[:, 1]), np.interp(s, cb[:, 0], cb[:, 1])
            frac.append((t - ta) / (tb - ta) if abs(tb - ta) > 1.0 else np.nan)
        frac = np.asarray(frac)
        if np.isnan(frac).all():
            continue
        t_start, dur, i0 = _fit_sinusoid(np.asarray(tr["t"])[idx], frac, j - lo)
        s_start = r.ref.project(tr["x"][idx[i0]], tr["y"][idx[i0]])[0]
        _, sec = r.section_at(s_start)
        if a in sec.lanes and bb in sec.lanes:
            delta = sec.lanes.index(a) - sec.lanes.index(bb)          # dương = sang trái
        else:
            delta = 1 if net.lanes[a]["left"] == bb else -1
        # offset đích: lệch so với tâm làn mới lúc đổi làn kết thúc (không phải cuối cửa sổ: sau đó xe có thể trôi)
        i_end = idx[min(int(np.searchsorted(np.asarray(tr["t"])[idx], t_start + dur)), len(idx) - 1)]
        _, _, _, off = net.lane_position(tr["x"][i_end], tr["y"][i_end], bb)
        e = xosc.Event(f"{name}_lc{n}", xosc.Priority.override)
        info = _add_trigger(e, f"t_{name}_lc{n}", t_start, trigger)
        e.add_action(f"{name}_lc{n}", xosc.RelativeLaneChangeAction(delta, name, xosc.TransitionDynamics(
            xosc.DynamicsShapes.sinusoidal, xosc.DynamicsDimension.time, dur), target_lane_offset=off))
        b.events.append((name, e))
        out.append(dict(t=round(t_start, 2), duration=round(dur, 2), lanes=delta, **info))
    return out


def lateral_progress(net: Network, tr: dict, lanes: list, sigma: int) -> np.ndarray:
    """Vị trí ngang liên tục qua mọi road, tính bằng số làn theo hướng `sigma` (+1 = sang trái).

    Mỗi khung: độ lệch so với tâm làn được gán / bề rộng làn đó. Khi nhãn làn đổi sang làn kề, giá trị này nhảy
    khoảng ±1; cộng bù như mở pha (phase unwrapping) để được chuỗi liên tục. Khung ngoài mạng: NaN.
    """
    u = np.full(len(tr["t"]), np.nan)
    for i, lid in enumerate(lanes):
        if lid not in net.lane_road:
            continue
        r = net.lane_road[lid]
        s, t, _ = r.ref.project(tr["x"][i], tr["y"][i])
        _, sec = r.section_at(s)
        e = sec.edges(s)
        k = sec.lanes.index(lid) if lid in sec.lanes else int(np.argmin([abs(t - (e[m] + e[m + 1]) / 2)
                                                                          for m in range(len(sec.lanes))]))
        w = max(float(e[k] - e[k + 1]), 1.0)
        u[i] = sigma * (t - (e[k] + e[k + 1]) / 2) / w
    out, n, prev = u.copy(), 0, None
    for i in range(len(u)):
        if np.isnan(u[i]):
            continue
        if prev is not None:
            n += int(round(u[prev] - u[i]))          # nhảy ~ −1: sang làn kế theo hướng sigma
        out[i] = u[i] + n
        prev = i
    return out


def _can_start(net: Network, tr: dict, lanes: list, i: int, delta: int) -> bool:
    """esmini chỉ thực hiện đổi làn nếu lúc bắt đầu xe ở road có làn đích (connecting road 1 làn: bỏ qua)."""
    lid = lanes[i]
    if lid not in net.lane_road or net.lane_road[lid].junction > 0:
        return False
    r = net.lane_road[lid]
    _, sec = r.section_at(r.ref.project(tr["x"][i], tr["y"][i])[0])
    cur = sec.lane_id(lid)
    return cur is not None and -len(sec.lanes) <= cur + delta <= -1


def _can_start_margin(net: Network, tr: dict, lanes: list, od: np.ndarray, i: int, delta: int, margin: float) -> bool:
    """`_can_start` cho mọi khung trong ±`margin` m quãng đường quanh khung i.

    Xe esmini lệch dọc chút ít so với log: điểm bắt đầu sát ranh giao lộ thì xe mô phỏng có thể còn (hoặc đã) ở
    connecting road và esmini bỏ lệnh.
    """
    if margin <= 0:
        return _can_start(net, tr, lanes, i, delta)
    near = np.flatnonzero(np.abs(od - od[i]) <= margin)
    return all(_can_start(net, tr, lanes, int(k), delta) for k in near)


def transfer_lane_changes(b: Builder, net: Network, name: str, tr: dict, seq: list, trigger=None,
                          margin: float = 0.0) -> list[dict]:
    """Đổi làn để đi đúng làn nối giữa hai road của route (thường kéo qua giao lộ).

    Lane link chỉ đi từ một làn cụ thể; log có thể đổi làn từ từ qua ranh giới road và giao lộ (không bắt được
    trong `lateral_changes`). Hai trường hợp:
    - road thường p → road kế: làn ra của p trong log khác làn nối sang road kế → đổi làn, mốc = khung cuối trên p;
    - giao lộ p → road thường q: làn nối của p dẫn vào làn khác làn log vào q (rẽ rộng) → mốc = khung đầu trên q.
    Thời điểm, thời lượng: khớp sin (`_fit_sinusoid`) vào `lateral_progress` quanh mốc (±5 s, mọi road). esmini
    giữ lệnh đổi làn khi xe qua ranh road/giao lộ, nhưng bỏ qua lệnh bắt đầu trong connecting road; khi đó dời
    điểm bắt đầu về khung gần nhất xe ở road thường có làn đích, giữ thời điểm kết thúc.
    """
    lanes, _ = detect.assign_lanes(np.c_[tr["x"], tr["y"]], np.asarray(tr["h"]), net.mp)
    t_all = np.asarray(tr["t"], float)
    od = np.maximum.accumulate(odometer(tr))
    out = []
    for n, ((p, _, _, p_exit), (q, q_entry, _, _)) in enumerate(zip(seq[:-1], seq[1:])):
        frames_p = np.flatnonzero([lid in p.span for lid in lanes])
        frames_q = np.flatnonzero([lid in q.span for lid in lanes])
        if p.junction < 0:
            if q.junction > 0:
                need = q.lane_pred.get(-1)
            elif p.succ and p.succ[:2] == ("road", q.id):
                need = next((k for k, v in p.lane_succ.items() if v == q_entry), None)
            else:
                continue
            if need is None or need == p_exit or not (-len(p.sections[-1].lanes) <= need <= -1) or not len(frames_p):
                continue
            delta, ref, before = need - p_exit, int(frames_p[-1]), int(frames_p[-1])
        elif q.junction < 0:
            linked = p.lane_succ.get(-1)
            if linked is None or linked == q_entry or not len(frames_q):
                continue
            delta, ref = q_entry - linked, int(frames_q[0])
            before = int(frames_p[-1]) if len(frames_p) and frames_p[-1] < ref else ref
        else:
            continue
        prog = lateral_progress(net, tr, lanes, 1 if delta > 0 else -1)
        if np.isnan(prog[before]):
            continue
        base = np.floor(prog[before] + 0.5)              # số làn đã dịch tính tới mốc trước khi đổi
        idx = np.arange(max(0, ref - LC_WINDOW), min(len(t_all), ref + LC_WINDOW + 1))
        frac = (prog[idx] - base) / abs(delta)
        if np.isnan(frac).all():
            continue
        t_start, dur, i0 = _fit_sinusoid(t_all[idx], frac, ref - idx[0])
        t_end = t_start + dur
        i_start = int(np.searchsorted(t_all, t_start))
        if not _can_start_margin(net, tr, lanes, od, min(i_start, len(t_all) - 1), delta, margin):
            ok = [i for i in range(len(t_all)) if _can_start_margin(net, tr, lanes, od, i, delta, margin)]
            early = [i for i in ok if i <= i_start and t_end - t_all[i] <= LC_DUR[1]]
            late = [i for i in ok if i > i_start]
            if early and (not late or t_start - t_all[early[-1]] <= t_all[late[0]] - t_start):
                t_start = max(float(t_all[early[-1]]), 0.05)
            elif late:
                t_start = float(t_all[late[0]])
            else:
                continue
            dur = max(t_end - t_start, LC_DUR[0])
        e = xosc.Event(f"{name}_jc{n}", xosc.Priority.override)
        info = _add_trigger(e, f"t_{name}_jc{n}", t_start, trigger)
        e.add_action(f"{name}_jc{n}", xosc.RelativeLaneChangeAction(delta, name, xosc.TransitionDynamics(
            xosc.DynamicsShapes.sinusoidal, xosc.DynamicsDimension.time, dur)))
        b.events.append((name, e))
        out.append(dict(t=round(t_start, 2), duration=round(dur, 2), lanes=delta,
                        road=p.id if p.junction < 0 else q.id, **info))
    return out


LAT_TOL_M = 0.1        # c2: độ lệch ngang nội suy tuyến tính giữa hai mốc lệnh sai khác log tối đa chừng này
LAT_MAX_STEP = 2.0      # c2: hai mốc lệnh bám độ lệch ngang cách nhau tối đa chừng này (s)
LAT_END_M = 1.0         # không đổi số làn trong 1 m đầu/cuối road
LAT_SWITCH_S = 0.1      # thời lượng lệnh đổi số làn (chỉ đổi nhãn, vị trí thực không đổi)
LAT_SEC_MARGIN_M = 0.5  # không đổi số làn khi ranh laneSection cách đoạn lệnh đổi số làn sẽ chạy ít hơn chừng này
LAT_INSIDE_M = 0.25     # chỉ đổi số làn khi xe đã cách mép làn mới ít nhất ngần này
LAT_MAX_DEG = 25.0      # vị trí ngang đổi mỗi khung <= quãng đi × tan(25°): esmini quay xe theo hướng dịch chuyển
LAT_TRIG_MIN_M = 0.5    # lệnh ngang có mốc quãng đường dưới mức này (xe chưa lăn bánh) kích theo thời gian
LAT_V_HOLD = 0.5        # m/s, xe chậm hơn thì giữ nguyên vị trí ngang (xe đứng mà dịch ngang theo nhiễu log thì quay 90°)


def _overflow(r, x, y) -> float:
    """Quãng đường điểm (x, y) vượt quá cuối road `r` (> 0) theo tiếp tuyến ở cuối; chưa tới cuối: ≤ 0."""
    ex, ey, eh = r.ref.at(r.ref.length)
    return (x - ex) * np.cos(eh) + (y - ey) * np.sin(eh)


def _center(sec, key, s):
    e = sec.edges(s)
    i = sec.lanes.index(key)
    return (e[i] + e[i + 1]) / 2, e[i] - e[i + 1]


def _inside(sec, key, s, t, margin=LAT_INSIDE_M):
    """Điểm có tọa độ ngang t nằm trong làn `key` của .xodr tại s. Đa giác làn AV2 chồng nhau ở chỗ tách/nhập làn nên
    nhãn làn của log có thể là làn mới mọc chỉ rộng vài chục cm; esmini đổi số làn sang đó rồi gán lại xe vào làn chứa
    nó, nhãn làn mà `lateral_track` theo dõi lệch với esmini và mọi lệnh bám độ lệch sau đó lệch đúng khoảng cách hai
    tâm làn (xe trôi sang làn bên). Cuối lệnh đổi số làn esmini cũng tìm lại làn theo vị trí: xe còn sát mép (cách
    < `margin`) thì về lại làn cũ, nên chỉ đổi khi xe đã nằm hẳn trong làn mới."""
    e = sec.edges(s)
    i = sec.lanes.index(key)
    return e[i + 1] + margin <= t <= e[i] - margin


def _nearest_key(sec, s, t):
    e = sec.edges(s)
    return sec.lanes[int(np.argmin([abs(t - (e[i] + e[i + 1]) / 2) for i in range(len(sec.lanes))]))]


def _exit_lanes(net: Network, r, r2) -> set:
    """Số làn (id OpenDRIVE) ở laneSection cuối của road `r` có liên kết sang road `r2` trong .xodr."""
    if not r.succ:
        return set()
    kind, eid, _ = r.succ
    if kind == "road":
        return {a for a, q in r.lane_succ.items() if q is not None} if eid == r2.id else set()
    return {a for inc, con, _, links in net.connections.get(eid, []) if inc == r.id and con == r2.id for a, _ in links}


def _next_road_lane(net: Network, r, key, r2, s2, t2):
    """Làn (khóa AV2) esmini vào ở road `r2` khi rời `r` từ làn `key`, theo liên kết làn đã ghi trong .xodr."""
    last = r.sections[-1]
    lid = last.lane_id(key) if key in last.lanes else None
    q = None
    if lid is not None and r.succ:
        kind, eid, _ = r.succ
        if kind == "road":
            q = r.lane_succ.get(lid)
        else:
            for inc, con, _, links in net.connections.get(eid, []):
                if inc == r.id and con == r2.id:
                    q = dict(links).get(lid)
    first = r2.sections[0]
    if q is not None and -len(first.lanes) <= q <= -1:
        return first.lanes[-q - 1]
    return _nearest_key(first, s2, t2)


def _pos_speed(t, x, y, half=5) -> np.ndarray:
    """Tốc độ từ vị trí: dịch chuyển ròng trong ±`half` khung chia thời gian (`speed_rep` của AV2 có thể bằng 0 ở đầu
    track khi xe đang chạy)."""
    t, xy = np.asarray(t, float), np.c_[x, y].astype(float)
    i = np.arange(len(t))
    lo, hi = np.maximum(i - half, 0), np.minimum(i + half, len(t) - 1)
    return np.hypot(*(xy[hi] - xy[lo]).T) / np.maximum(t[hi] - t[lo], 1e-3)


def _lat_knots(t_all, states, v=None) -> list[int]:
    """Mốc (chỉ số khung) của các lệnh bám độ lệch ngang: bắt buộc ở khung đầu/cuối và khung đổi số làn
    (LaneOffsetAction chạy tiếp qua ranh road; độ lệch nhảy ở ranh thì tự có mốc hai bên); giữa các mốc bắt buộc chọn
    thêm bằng Douglas–Peucker trên chuỗi độ lệch (sai số ≤ `LAT_TOL_M`, hai mốc cách nhau ≤ `LAT_MAX_STEP` s). esmini đứng một bước ở đầu mỗi lệnh ngang mới (vận tốc ngang về 0, quỹ đạo
    gấp khúc), lưới cố định 0,5 s làm xe đi cong thành zíc zắc; ít lệnh hơn thì ít gấp khúc hơn. Có tốc độ `v` thì tách
    thêm đoạn có tốc độ ngang trung bình > 2 × tốc độ dọc nhỏ nhất trong đoạn × tan(`LAT_MAX_DEG`): esmini dịch ngang
    đều theo thời gian, đoạn kéo tới lúc xe gần dừng thì xe quay ngang ở cuối đoạn; khung chậm hơn `LAT_V_HOLD` đã
    giữ độ lệch nên mốc rơi vào lúc xe bắt đầu giữ."""
    n = len(states)
    forced = {0, n - 1} | {k for k, st in enumerate(states) if st[2]}
    if v is not None:       # bắt đầu / hết đoạn giữ độ lệch (xe chậm hơn LAT_V_HOLD): không lệnh ngang nào chạy vắt qua
        hold = np.asarray(v) < LAT_V_HOLD
        forced |= {k for k in range(1, n) if hold[k] != hold[k - 1]}
    forced = sorted(forced)
    keep = set(forced)

    def split(a, b):
        if b - a < 2:
            return
        ta, tb, va, vb = t_all[a], t_all[b], states[a][1], states[b][0]
        ts = t_all[a + 1:b]
        vs = np.array([states[k][0] for k in range(a + 1, b)])
        err = np.abs(vs - (va + (vb - va) * (ts - ta) / max(tb - ta, 1e-9)))
        m = int(np.argmax(err))
        steep = (v is not None and abs(vb - va) > 0.005
                 and abs(vb - va) / max(tb - ta, 1e-9) > 2 * float(np.min(v[a:b + 1])) * np.tan(np.radians(LAT_MAX_DEG)))
        if err[m] > LAT_TOL_M or tb - ta > LAT_MAX_STEP or steep:
            k = a + 1 + (m if err[m] > LAT_TOL_M else (b - a) // 2 - 1)
            keep.add(k)
            split(a, k)
            split(k, b)

    for a, b in zip(forced[:-1], forced[1:]):
        split(a, b)
    return sorted(keep)


def lateral_track(b: Builder, net: Network, name: str, tr: dict, roads: list, key0, trigger, profile=None) -> list[dict]:
    """Bám vị trí ngang của log bằng chuỗi lệnh ngang ngắn (bản c2), thay cho đổi làn hình sin.

    Đi theo đúng chuỗi road của route mà esmini chạy và mô phỏng làn hiện tại của esmini (liên kết làn giữa road,
    giữa laneSection như trong .xodr). Mỗi đoạn giữa hai mốc (`_lat_knots`) một lệnh đưa độ lệch so với tâm làn tới độ
    lệch của log ở mốc kế tiếp, kích theo quãng đường đã đi. Khi nhãn làn của log (cùng nguồn với route) sang làn kề
    trên road thường: đổi số làn tại đúng mốc đó (RelativeTargetLane ±1 trong 0,1 s, độ lệch đích = vị trí thực: chỉ đổi nhãn; chỉ khi xe đã nằm hẳn
    trong làn mới và lệnh không chạy qua ranh laneSection; lệnh dịch ngang sau đó chờ lệnh này xong). Dịch ngang dùng
    LaneOffsetAction tuyến tính (vận tốc ngang không đổi, xong đúng dt): một LaneChangeAction còn chạy khi xe
    qua ranh laneSection có số làn đổi làm esmini đặt lại vị trí và nhảy dọc vài mét. LaneOffsetAction chạy được cả trong
    connecting road; chỉ lệnh đổi số làn mới cần road thường.
    """
    t_all = np.asarray(tr["t"], float) - tr["t"][0]
    labels, _ = detect.assign_lanes(np.c_[tr["x"], tr["y"]], np.asarray(tr["h"]), net.mp)
    ri, key, sec_i = 0, key0, None
    # tốc độ để giữ độ lệch: nhỏ hơn của tốc độ từ vị trí log và profile tốc độ esmini sẽ chạy (`profile`, (t, v) từ
    # đầu track): esmini dừng sớm hơn log một chút thì lệnh ngang lúc đó vẫn làm xe quay ngang
    v_all = _pos_speed(t_all, tr["x"], tr["y"])
    if profile:
        pt, pv = np.asarray(profile, float).T
        v_all = np.minimum(v_all, np.interp(t_all, pt, pv))
    if abs(odometer(tr)[-1]) < STILL_M and np.nanmax(tr["v"]) < STILL_V:
        v_all[:] = 0.0        # xe đứng yên như pos_profile (esmini tốc độ 0): vị trí rung không thành lệnh ngang
    o_prev = None         # (road, làn, độ lệch đã giới hạn) ở khung trước
    states = []           # mỗi khung: (độ lệch theo làn trước khi đổi, theo làn sau khi đổi, đổi số làn: 0/±1)
    xs, ys = list(tr["x"]), list(tr["y"])
    for f, (x, y, lab) in enumerate(zip(xs, ys, labels)):
        r = roads[ri]
        while ri + 1 < len(roads) and _overflow(r, x, y) > 0:
            r2 = roads[ri + 1]
            s2, t2, _ = r2.ref.project(x, y)
            key = _next_road_lane(net, r, key, r2, s2, t2)
            ri, r, sec_i = ri + 1, r2, 0
        s, t, _ = r.ref.project(x, y)
        i, sec = r.section_at(s)
        if sec_i is not None and i != sec_i and key not in sec.lanes:
            prev = r.sections[sec_i]
            q = net._nearest(sec, prev, key, net._succ(key)) if key in prev.lanes else None
            key = sec.lanes[-q - 1] if q else _nearest_key(sec, s, t)
        elif key not in sec.lanes:
            key = _nearest_key(sec, s, t)
        sec_i = i
        c, w = _center(sec, key, s)
        off, switch = t - c, 0
        # esmini đặt hướng xe theo vận tốc dọc + ngang: xe đứng / bò mà độ lệch ngang đổi (nhiễu vị trí log) thì quay
        # ngang tới 90°. Giới hạn tốc độ đổi độ lệch theo tốc độ dọc, xe chậm hơn LAT_V_HOLD thì giữ độ lệch
        if o_prev is not None and o_prev[0] is r and o_prev[1] == key:
            step = v_all[f] * (t_all[f] - t_all[f - 1]) * np.tan(np.radians(LAT_MAX_DEG)) if v_all[f] >= LAT_V_HOLD else 0.0
            off = o_prev[2] + float(np.clip(off - o_prev[2], -step, step))
            t = c + off
        pre = off
        j = sec.lanes.index(key)
        # đổi số làn theo nhãn làn của log (cùng nguồn với route), sang làn kề, trên road thường
        # không đổi khi lệnh đổi số làn (LAT_SWITCH_S, kích ở bước sau) còn chạy lúc qua ranh laneSection: esmini
        # đứng s vài bước và nhảy ngang (xe tụt lại sau log)
        reach = float(tr["v"][f]) * (LAT_SWITCH_S + 0.1) + LAT_SEC_MARGIN_M
        near_sec = any(s - LAT_SEC_MARGIN_M <= q.s0 <= s + reach for q in r.sections[1:])
        if (r.junction < 0 and LAT_END_M <= s <= r.ref.length - LAT_END_M and lab != key and lab in sec.lanes
                and abs(sec.lanes.index(lab) - j) == 1 and _inside(sec, lab, s, t) and not near_sec):
            switch = 1 if sec.lanes.index(lab) < j else -1    # chỉ số nhỏ hơn = bên trái
            key = lab
            c, w = _center(sec, key, s)
            off = t - c
        # khung cuối được đổi số làn trên road thường trước road kế của route: phải ở làn có liên kết sang road đó,
        # nếu không esmini rẽ vào connecting road khác (log có thể đổi làn ngay trong giao lộ)
        if (r.junction < 0 and ri + 1 < len(roads) and sec is r.sections[-1] and LAT_END_M <= s <= r.ref.length - LAT_END_M
                and (f + 1 == len(xs) or _overflow(r, xs[f + 1], ys[f + 1]) > 0
                     or r.ref.project(xs[f + 1], ys[f + 1])[0] > r.ref.length - LAT_END_M)):
            need = _exit_lanes(net, r, roads[ri + 1])
            if need and sec.lane_id(key) not in need:
                j = sec.lanes.index(key)
                j2 = min((-q - 1 for q in need if 0 <= -q - 1 < len(sec.lanes)), key=lambda k: abs(k - j))
                switch += j - j2
                key = sec.lanes[j2]
                c, w = _center(sec, key, s)
                off = t - c
        states.append((pre, off, switch))
        o_prev = (r, key, off)
    idx = _lat_knots(t_all, states, v_all)
    out = []

    def emit(tag, t0, action, after=None):
        e = xosc.Event(f"{name}_{tag}", xosc.Priority.override)
        if after is None and trigger is not None and t0 > 0.05 and trigger("_", t0)[1] < LAT_TRIG_MIN_M:
            # xe chưa lăn bánh tới mốc (đứng / vừa nhích): quãng đường ~0 thì trigger quãng đường kích ngay lúc t = 0
            # khi xe còn đứng, esmini quay xe ngang; kích theo thời gian
            info = _add_trigger(e, f"t_{name}_{tag}", t0, None)
        elif after is None:
            info = _add_trigger(e, f"t_{name}_{tag}", max(t0, 0.0), trigger)
        else:       # ngay sau khi lệnh `after` xong (lệnh ngang mới cắt lệnh ngang đang chạy của cùng xe)
            info = {}
            e.add_trigger(xosc.ValueTrigger(f"t_{name}_{tag}", 0.0, xosc.ConditionEdge.none, xosc.StoryboardElementStateCondition(
                xosc.StoryboardElementType.event, f"{name}_{after}", xosc.StoryboardElementState.completeState)))
        e.add_action(f"{name}_{tag}", action)
        b.events.append((name, e))
        return info

    for n, (ka, kb) in enumerate(zip(idx[:-1], idx[1:])):
        rel, t0, t1 = states[ka][2], float(t_all[ka]), float(t_all[kb])
        start = states[ka][1]
        after = None
        if rel:          # đổi số làn: chỉ đổi nhãn (0,1 s, độ lệch đích = vị trí thực hiện tại), rồi dịch ngang bằng
            # LaneOffsetAction. LaneChangeAction còn chạy khi xe qua ranh laneSection có số làn đổi thì esmini nhảy dọc.
            info = emit(f"lc{n}", t0, xosc.RelativeLaneChangeAction(rel, name, xosc.TransitionDynamics(
                xosc.DynamicsShapes.linear, xosc.DynamicsDimension.time, LAT_SWITCH_S), target_lane_offset=round(float(start), 3)))
            out.append(dict(t=round(t0, 2), lanes=rel, **info))
            t0 += LAT_SWITCH_S
            # lệnh dịch ngang chạy sau khi lệnh đổi số làn xong: kích theo quãng đường thì tốc độ esmini lệch log một
            # chút là lệnh dịch ngang bắt đầu trước, cắt lệnh đổi số làn giữa chừng, esmini giữ số làn cũ và mọi lệnh
            # bám độ lệch sau đó lệch một bề rộng làn
            after = f"lc{n}"
        target = round(float(states[kb][0]), 3)          # theo làn đang dùng tới mốc kb (trước khi đổi ở kb)
        delta, dt = abs(target - start), t1 - t0
        if delta < 0.005 or dt < 0.05:
            continue
        # LaneOffsetAction tuyến tính: vận tốc ngang không đổi trong đoạn, tới đúng đích ở mốc. Hình sin bắt đầu và
        # dừng mỗi đoạn ở vận tốc ngang 0 nên xe đi cong thành bậc thang (zíc zắc). esmini 3.11 tính thời lượng dạng
        # linear như dạng cubic: T = √(6·|Δ|/maxLateralAcc). Mỗi lệnh mới vẫn đứng một bước esmini lúc bắt đầu.
        emit(f"lat{n}", t0, xosc.AbsoluteLaneOffsetAction(target, xosc.DynamicsShapes.linear,
                                                          round(6 * delta / dt ** 2, 4), continuous=False), after)
    return out


def _trim(tracks: dict, a: float, b: float) -> dict:
    """Cắt quỹ đạo về [a, b] s (giữ mốc thời gian gốc)."""
    out = {}
    for n, tr in tracks.items():
        t = np.asarray(tr["t"])
        m = (t >= a - 1e-6) & (t <= b + 1e-6)
        out[n] = {k: (np.asarray(v)[m].tolist() if isinstance(v, list) and len(v) == len(t) else v) for k, v in tr.items()}
    return out


def build_case(case: dict, out: Path, full: bool = False, fixed: bool = False):
    """Dựng .xodr + .xosc, chạy esmini.

    `full=False`: cửa sổ logical của sự kiện (như sản phẩm). `full=True`: cả đoạn log mà Ego và Actor cùng có mặt
    (tối đa 11 s); tốc độ mọi xe theo log, riêng Actor phanh gấp dùng mô hình 3 pha trong cửa sổ sự kiện.
    `fixed=True` (bản c2): vị trí xe ở 10 khung đầu/cuối track dựng lại từ vận tốc AV2 (`repair_track_edges`, cả
    log để so); tốc độ xe từ vị trí log (`pos_profile`); vị trí ngang bám log bằng LaneOffsetAction ngắn, đổi số làn
    theo nhãn làn log và theo liên kết sang road kế của route (`lateral_track`); Actor phanh gấp 3 pha có mốc tìm theo
    lưới 0,1 s (`braking_profile`); người đi bộ theo đường đi dày 0,3 s; xe lùi chuyển sang quỹ đạo log có mốc thời
    gian (`reverse_start`); làn giao lộ cắt tại ranh road kề (`_snap_ends`); road cụt nối dài (`_extend_dead_ends`).
    """
    sid = case["scene_id"]
    trk, mp, raw_map, origin, events = load_scene(sid)
    i = case["event_index"]
    ev = events[i] if i < len(events) else None
    if ev is None or ev["event_type"] != case["event_type"] or str(ev["actor_id"]) != str(case["actor_id"]):
        # cases*.json chọn theo detector cũ (≤ 3.0.0); detector 4.0.0 (R54) trả event khác => không dựng nhầm ca
        raise ValueError(f"{sid[:8]}-{i}: event không còn khớp detector hiện tại "
                         f"({case['event_type']} {case['actor_id']} -> {ev and (ev['event_type'], ev['actor_id'])})")
    lg = logical_for(ev, trk, sid, i)
    kind = lg["event_type"]
    shift = 0.0                     # mốc bắt đầu cửa sổ sự kiện trong thời gian kịch bản
    run = lg
    if full:
        spans = [series(trk, lg[k], 0, 10 ** 6).index for k in ("ego_id", "actor_id")]
        f0, f1 = max(int(i.min()) for i in spans), min(int(i.max()) for i in spans)
        run = dict(lg, f0=f0, f1=f1, duration=(f1 - f0) / 10)
        shift = (lg["f0"] - f0) / 10
    tracks = entity_tracks(run, trk, repair=fixed)     # c2: vị trí 10 khung đầu/cuối track dựng lại từ vận tốc

    def log_profile(name):
        if fixed and tracks[name]["kind"] == "car":
            return pos_profile(tracks[name])
        return _speed_profile(series(trk, tracks[name]["track_id"], run["f0"], run["f1"]), run["f0"], run["f1"])
    net = Network(mp, tracks, extend=fixed)
    net.write(out / ROAD_FILE)

    b = Builder()
    placement = {}

    def place_vehicle(name, tr, profile, v0):
        b.ents.add_scenario_object(name, _car(name.lower()))
        full_tr, full_profile, rev = tr, profile, (reverse_start(tr) if fixed else None)
        off = offroad_start(tr, mp) if fixed else None
        cut = off if off is not None and (rev is None or off < rev) else rev
        if cut is not None:            # c2: bám làn tới lúc bắt đầu lùi / rời làn, sau đó theo vị trí log có mốc thời gian
            n = len(tr["t"])
            tr = {k: (v[:cut + 1] if isinstance(v, list) and len(v) == n else v) for k, v in tr.items()}
            t_cut = tr["t"][-1] - tr["t"][0]
            # lệnh tốc độ sau mốc này cắt FollowTrajectoryAction (cùng miền dọc): bỏ
            profile = [p for p in profile if p[0] < t_cut - 1e-6] + ([[t_cut, 0.0]] if cut == rev else [])
        lid = net.match(tr["x"][0], tr["y"][0], tr["h"][0])
        seq = []
        if lid is not None:
            r, lane_id, s, off = net.lane_position(tr["x"][0], tr["y"][0], lid,
                                                   {k for _, k in net.lane_sequence(tr)})
            full = net.road_sequence(tr)
            seq = net.route(full) if full else []
            if seq and seq[0][0] is not r:
                seq = [(r, lane_id, s, lane_id)] + [x for x in seq if net.reachable(r.id, x[0].id, 8)]
            # route phải tới được road cuối của log; không thì xe sẽ chạy lệch khỏi đường log
            if full and (not seq or seq[-1][0] is not full[-1][0]):
                lid = None
            # bắt đầu giữa giao lộ mà hướng xe lệch xa làn nối: xe đang đi cung rẽ khác (rẽ rộng/cắt góc),
            # đặt theo làn sẽ bị xoay đầu tức thời và đi sai cung
            if lid is not None and r.junction > 0 and abs(wrap(tr["h"][0] - r.ref.at(s)[2])) > np.radians(JUNCTION_HEADING_DEG):
                lid = None
        if lid is not None:
            b.init.add_init_action(name, xosc.TeleportAction(xosc.LanePosition(s, off, lane_id, r.id)))
            # esmini 3.11 segfault khi waypoint cuối của route nằm trên connecting road cụt (junction, không có road
            # sau; gặp ở mép vùng bản đồ đã cắt). Bỏ waypoint đó: xe vẫn vào junction, esmini chọn làn nối.
            wps = list(seq)
            while len(wps) > 1 and wps[-1][0].junction > 0 and not wps[-1][0].succ:
                wps = wps[:-1]
            if len(wps) > 1:
                route = xosc.Route(f"{name}_route")
                # đoạn xe đi trên mỗi road: tới cuối road nếu còn road sau trong log, không thì tới điểm log cuối + 2 m
                def s_out(k, rr):
                    if k + 1 < len(seq):
                        return rr.ref.length
                    return min(rr.ref.project(tr["x"][-1], tr["y"][-1])[0] + 2.0, rr.ref.length)
                for k, (rr, ll, sm, _) in enumerate(wps):
                    if k == 0:
                        ll, sm = net.route_waypoint(r, lane_id, s, s, s_out(0, r))
                        rr = r
                    else:
                        ll, sm = net.route_waypoint(rr, ll, sm, 0.0, s_out(k, rr))
                    route.add_waypoint(xosc.LanePosition(sm, 0, ll, rr.id), xosc.RouteStrategy.shortest)
                b.init.add_init_action(name, xosc.AssignRouteAction(route))
            placement[name] = dict(mode="lane", road=r.id, lane=lane_id, s=round(s, 2), offset=round(off, 2),
                                   route=[x[0].id for x in seq])
            if fixed:      # c2: bám độ lệch ngang log theo chuỗi road của route
                _, sec0 = r.section_at(s)
                lcs = lateral_track(b, net, name, tr, [x[0] for x in seq] or [r], sec0.lanes[-lane_id - 1],
                                    distance_trigger(name, name, tr), profile)
            else:
                lcs = lane_change_events(b, net, name, tr) + transfer_lane_changes(b, net, name, tr, seq)
            if lcs:
                placement[name]["lane_changes"] = lcs
            if cut is not None:
                placement[name]["timed_from"] = timed_path_event(b, name, full_tr, cut)
                placement[name]["timed_reason"] = "reverse" if cut == rev else "off_road"
        else:          # không bám làn: cả quỹ đạo và tốc độ log, không cắt
            tr, profile = full_tr, full_profile
            pts = path_points(tr)
            x0, y0, h0 = pts[0] if pts else (tr["x"][0], tr["y"][0], tr["h"][0])
            b.init.add_init_action(name, xosc.TeleportAction(xosc.WorldPosition(x0, y0, 0, h0)))
            if pts:
                b.trajectory(name, pts)
            placement[name] = dict(mode="trajectory")
        b.init.add_init_action(name, xosc.AbsoluteSpeedAction(max(v0, 0.0), STEP))
        if profile:
            b.speed_events(name, profile)
        return placement[name]

    by_log = full or fixed          # bản c2: profile từ vị trí log cả khi chạy cửa sổ sự kiện
    ego_profile = log_profile("Ego") if by_log else lg["ego_profile"]
    place_vehicle("Ego", tracks["Ego"], ego_profile,
                  ego_profile[0][1] if fixed else tracks["Ego"]["v"][0] if full else lg["ego_v0"])
    actor_is_car = kind != "pedestrian_crossing"
    actor_profile = log_profile("Actor") if (full or (fixed and actor_is_car)) else lg["actor_profile"]
    actor_v0 = (actor_profile[0][1] if fixed and actor_is_car else
                tracks["Actor"]["v"][0] if full else lg["actor_v0"])
    actor = tracks["Actor"]
    if kind == "pedestrian_crossing" and fixed:
        # c2: đường đi dày (0,3 s, ≥ 0,3 m) giữ được đoạn vòng ở cuối; tốc độ khớp tiến độ dọc chính polyline
        b.ents.add_scenario_object("Actor", _ped())
        pts = path_points(actor, every=PED_EVERY, min_gap=PED_MIN_GAP, tail=25.0)
        prof = path_profile(actor, pts)
        b.init.add_init_action("Actor", xosc.TeleportAction(xosc.WorldPosition(*pts[0][:2], 0, pts[0][2])))
        b.init.add_init_action("Actor", xosc.AbsoluteSpeedAction(prof[0][1], STEP))
        b.trajectory("Actor", pts)
        b.speed_events("Actor", prof, priority=xosc.Priority.parallel)
        placement["Actor"] = dict(mode="trajectory", path_points=len(pts))
    elif kind == "pedestrian_crossing":
        b.ents.add_scenario_object("Actor", _ped())
        pts = path_points(actor, every=1.0, tail=25.0)
        b.init.add_init_action("Actor", xosc.TeleportAction(xosc.WorldPosition(*pts[0][:2], 0, pts[0][2])))
        b.init.add_init_action("Actor", xosc.AbsoluteSpeedAction(actor_v0, STEP))
        b.trajectory("Actor", pts)
        b.speed_events("Actor", actor_profile, priority=xosc.Priority.parallel)
        placement["Actor"] = dict(mode="trajectory")
    elif kind == "hard_braking" and fixed:     # c2: 3 pha khớp quãng đường log (`braking_profile`)
        prof, phases = braking_profile(actor, (shift, shift + lg["duration"]))
        place_vehicle("Actor", actor, prof, prof[0][1])
        placement["Actor"]["braking"] = phases
    elif kind == "hard_braking":
        place_vehicle("Actor", actor, None, actor_v0)
        if full:            # ngoài cửa sổ sự kiện: tốc độ theo log
            w1 = shift + lg["duration"]
            b.speed_events("Actor", [pt for pt in actor_profile if pt[0] <= shift + 1e-6] or [[0.0, actor_v0]])
            tail = [pt for pt in actor_profile if pt[0] >= w1 - 1e-6]
            if len(tail) > 1:
                post = Builder()
                post.speed_events("Actor_post", tail)
                b.events += [("Actor", e) for _, e in post.events]
        e1 = xosc.Event("pre", xosc.Priority.override)
        e1.add_trigger(sim_trigger("t_pre", shift + 0.05))
        e1.add_action("pre_v", xosc.AbsoluteSpeedAction(lg["brake_v_start"], lin(lg["t_event"])))
        v_after = max(lg["brake_v_start"] - lg["brake_decel"] * lg["event_dur"], 0.0)
        e2 = xosc.Event("brake", xosc.Priority.override)
        e2.add_trigger(sim_trigger("t_brake", shift + lg["t_event"]))
        e2.add_action("brake", xosc.AbsoluteSpeedAction(v_after, xosc.TransitionDynamics(
            xosc.DynamicsShapes.linear, xosc.DynamicsDimension.rate, max(lg["brake_decel"], 0.5))))
        t3 = lg["t_event"] + lg["event_dur"]
        e3 = xosc.Event("post", xosc.Priority.override)
        e3.add_trigger(sim_trigger("t_post", shift + t3))
        e3.add_action("post_v", xosc.AbsoluteSpeedAction(max(lg["actor_v1"], 0.0), lin(lg["duration"] - t3)))
        b.events += [("Actor", e1), ("Actor", e2), ("Actor", e3)]
    else:   # cut_in: tốc độ theo profile, đổi làn (nếu log có) do place_vehicle thêm
        place_vehicle("Actor", actor, None, actor_v0)
        b.speed_events("Actor", actor_profile, priority=xosc.Priority.parallel)

    for name, tr in tracks.items():
        if name.startswith("Bg"):
            prof = log_profile(name)
            place_vehicle(name, tr, prof, prof[0][1] if fixed else tr["v"][0])

    sc = b.scenario(f"{kind}_{sid[:8]}", run["duration"])          # esmini chỉ chạy cửa sổ `run`
    sc.write_xml(str(out / "scenario.xosc"))
    sim = simulate(out / "scenario.xosc", run["duration"])
    e0 = np.array([tracks["Ego"]["x"][0], tracks["Ego"]["y"][0]])
    n_sections = sum(len(r.sections) for r in net.roads)
    payload = dict(
        id=f"{sid[:8]}-{case['event_index']}", scene_id=sid, event_type=kind, tags=case["tags"],
        duration=run["duration"], t_event=shift + lg["t_event"], ego_track=lg["ego_id"], actor_track=lg["actor_id"],
        window=[round(shift, 2), round(shift + lg["duration"], 2)] if full else None,
        event=[round((case["t_start"] - run["f0"]) / 10, 2), round((case["t_end"] - run["f0"]) / 10, 2)],
        map=map_payload(raw_map, origin, e0),
        road=dict(lane_polys=net.lane_polys(), lines=[], n_roads=len(net.roads), n_sections=n_sections,
                  n_junctions=net.n_junctions, unlinked=net.unlinked, mid_exits=net.mid_exits, extended=net.extended),
        road_label=f"{len(net.roads)} road, {n_sections} laneSection, {net.n_junctions} junction"
                   + (f", {net.unlinked} chỗ tách/nhập nối rút gọn" if net.unlinked else "")
                   + (f", {net.mid_exits} làn rẽ ra giữa road chưa nối" if net.mid_exits else ""),
        placement=placement, log=tracks, sim=None, metrics=None, sim_ok=False, errors="",
        baseline_max_rel_dev=straight_baseline_dev(lg),
    )
    if sim:
        payload.update(sim=sim["entities"], sim_ok=sim["sim_ok"], errors=sim["errors"],
                       metrics=metrics(tracks, sim["entities"]))
        if full:
            a, z = payload["window"]
            payload["metrics_window"] = metrics(_trim(tracks, a, z), _trim(sim["entities"], a, z))
    return payload


METHOD_TITLE = "Hướng C — chuyển bản đồ AV2 quanh sự kiện sang OpenDRIVE (laneSection)"




def main(method_dir="c", cases_file=None, title_suffix=""):
    from viewer import write_html

    out_root = OUT_DIR / method_dir
    cases = json.loads(Path(cases_file).read_text(encoding="utf-8")) if cases_file else load_cases()
    payloads = []
    for case in cases:
        d = out_root / f"{case['scene_id'][:8]}-{case['event_index']}"
        d.mkdir(parents=True, exist_ok=True)
        p = build_case(case, d, full=method_dir.endswith("_full"), fixed=method_dir.startswith("c2"))
        (d / "payload.json").write_text(json.dumps(p), encoding="utf-8")
        m = p["metrics"] or {}
        print(p["id"], p["event_type"], "sim_ok", p["sim_ok"], "max_rel_dev",
              (m.get("max_rel_dev") or {}).get("d"), "window", ((p.get("metrics_window") or {}).get("max_rel_dev") or {}).get("d"),
              "ego", m.get("max_ego_err"), "actor", m.get("max_actor_err"),
              "|", p["road_label"], "|", {k: (v["mode"], v.get("lane_changes")) for k, v in p["placement"].items()
                                          if k in ("Ego", "Actor")}, p["errors"][:200])
        payloads.append(p)
    full = method_dir.endswith("_full")
    fixed = method_dir.startswith("c2")
    write_html(OUT_DIR / f"method_{method_dir}.html", payloads,
               METHOD_TITLE + (" — cả log" if full else "") + (" — bản c2" if fixed else "") + title_suffix)


if __name__ == "__main__":
    main(*sys.argv[1:])
