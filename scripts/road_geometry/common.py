"""Phần dùng chung cho thử nghiệm hình học đường (hướng B và B+D).

Thử nghiệm, không phải code sản phẩm: dùng lại detector và `extract_logical` của pipeline,
dựng đường OpenDRIVE bám đường đi của ego trong log, chạy esmini, đo lệch so với log.
Mọi tọa độ ở khung thế giới của scene đã dời gốc (như bảng track đã chuẩn hóa).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from scenariominer.pipeline_core import detect  # noqa: E402
from scenariominer.pipeline_core.logical import extract_logical, series, wrap  # noqa: E402
from scenariominer.pipeline_core.simulate import run_esmini  # noqa: E402

DATA_DIR = Path(r"D:/Data")
OUT_DIR = ROOT / "report" / "road_geometry"
CASES_FILE = OUT_DIR / "cases.json"
ESMINI = Path(r"D:/TestDatasets/tools/esmini_pkg/esmini-demo/bin/esmini.exe")

LANE_W_MIN, LANE_W_MAX, LANE_W_DEFAULT = 2.7, 4.5, 3.5
SAME_DIR_DEG = 35.0          # lệch hướng tối đa so với đường để coi là đi cùng chiều
MAX_BG = 5
BG_RADIUS = 60.0
MAX_BG_PED = 10              # người đi bộ nền tối đa trong bản c2 (R55)
BG_PED_RADIUS = 30.0         # m, người đi bộ nền có lúc cách Ego (cùng thời điểm) không quá mức này
BG_PED_PRESENCE = 0.95       # tỉ lệ khung tối thiểu người đi bộ nền có mặt trong cửa sổ
BG_PED_START_S = 0.5         # s, người đi bộ nền xuất hiện muộn nhất chừng này sau đầu cửa sổ


# ---------------------------------------------------------------- scene + event

def load_scene(scene_id: str):
    """(trk, mp, raw_map, origin, events) của một scene AV2."""
    sdir = DATA_DIR / scene_id
    df, m = detect.load_scenario(sdir)
    origin = detect.get_origin(df)
    res = detect.process_scenario(sdir)          # chuẩn hóa + detector như pipeline thật
    mp = detect.build_map(m, origin)
    return res.trk, mp, m, origin, res.events


def logical_for(event: dict, trk, scene_id: str, index: int) -> dict:
    ev = dict(event, event_id=f"{scene_id[:8]}-{index}", scenario_id=scene_id)
    return extract_logical(ev, trk)


def lane_info(mp, x: float, y: float, heading: float):
    """(lane_id, chiều rộng làn, số làn cùng chiều bên trái, bên phải) tại một điểm."""
    lane, _ = detect.assign_lanes(np.array([[x, y]]), np.array([heading]), mp)
    lid = lane[0]
    if lid is None:
        return None, LANE_W_DEFAULT, 0, 0
    ln = mp["lanes"][lid]
    p = np.array([[x, y]])
    dl, _ = detect.dist_to_polyline(p, ln["L"]) if len(ln["L"]) > 1 else (np.array([LANE_W_DEFAULT / 2]), None)
    dr, _ = detect.dist_to_polyline(p, ln["R"]) if len(ln["R"]) > 1 else (np.array([LANE_W_DEFAULT / 2]), None)
    width = float(np.clip(dl[0] + dr[0], LANE_W_MIN, LANE_W_MAX))

    def count(key):
        n, cur, seen = 0, ln, {lid}
        while cur[key] is not None and cur[key] in mp["lanes"] and cur[key] not in seen:
            seen.add(cur[key])
            cur = mp["lanes"][cur[key]]
            n += 1
        return n

    return lid, width, count("left"), count("right")


def geometry_tags(lg: dict, trk, mp) -> list[str]:
    """Ngữ cảnh đường của event: cong (hướng ego đổi > 15°), nút giao (ego/actor đi qua làn giao lộ),
    cắt ngang (actor lệch hướng ego > 35° lúc đầu)."""
    tags = []
    if lg["heading_change_deg"] > 15:
        tags.append("cong")
    inter = False
    for tid in (lg["ego_id"], lg["actor_id"]):
        d = series(trk, tid, lg["f0"], lg["f1"])
        if d.empty:
            continue
        use_heading = d.object_type.iloc[0] != "pedestrian"
        lanes, _ = detect.assign_lanes(d[["x", "y"]].values, d.heading.values, mp, use_heading=use_heading)
        inter |= any(lid is not None and mp["lanes"][lid]["inter"] for lid in lanes)
    if inter:
        tags.append("nut_giao")
    e = series(trk, lg["ego_id"], lg["f0"], lg["f0"])
    a = series(trk, lg["actor_id"], lg["f0"], lg["f0"])
    if lg["event_type"] != "pedestrian_crossing" and not e.empty and not a.empty:
        if abs(math.degrees(wrap(a.heading.iloc[0] - e.heading.iloc[0]))) > SAME_DIR_DEG:
            tags.append("cat_ngang")
    return tags or ["thang"]


EDGE_FRAMES = 10       # AV2: vị trí 10 khung đầu/cuối mỗi track bị kéo vào trong, vận tốc không bị


def repair_track_edges(d, n: int = EDGE_FRAMES):
    """Dựng lại vị trí `n` khung đầu và cuối của một track (toàn bộ track, index = timestep) từ tốc độ AV2.

    AV2 xử lý vị trí ở hai đầu mỗi track sai: tốc độ tính từ vị trí tụt ~một nửa ở khung đầu/cuối, hồi về sau
    ~10 khung; độ lớn vận tốc không bị (arXiv 2308.13839 mục 3.2; đo trên 600 scene val). Hướng của vận tốc và
    `heading` không dùng được: với xe khác AV chúng lệch hướng đi thật tới ~6° khi đổi làn. Vì vậy giữ hình dạng
    đường đi trong log, chỉ phân bố lại các khung dọc theo nó: quãng đường từ khung n (và khung cuối − n, giữ
    nguyên) tới mỗi khung ngoài = tích phân `speed_rep`; vượt quá đầu đường đi log thì kéo dài thẳng theo tiếp
    tuyến ở mép. Track đứt quãng hoặc ngắn hơn 2n + 5 khung: giữ nguyên.
    """
    ts = d.index.values
    if len(d) < 2 * n + 5 or np.any(np.diff(ts) != 1):
        return d
    d = d.copy()
    xy = np.c_[d.x.values, d.y.values].astype(float)
    v = np.clip(d.speed_rep.values.astype(float), 0, None)
    seg = np.r_[0.0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]       # quãng đường dọc đường đi log
    vint = np.r_[0.0, np.cumsum((v[1:] + v[:-1]) / 2 * 0.1)]            # quãng đường theo tốc độ

    def place(s_target, lo, hi):
        """Điểm trên đường đi log ở quãng đường `s_target`; ngoài [seg[lo], seg[hi]] thì kéo dài thẳng ở mép."""
        if s_target < seg[lo]:
            k = next((k for k in range(lo + 1, hi + 1) if seg[k] - seg[lo] > 0.3), None)
            if k is None:
                return xy[lo]
            u = (xy[k] - xy[lo]) / (seg[k] - seg[lo])
            return xy[lo] + u * (s_target - seg[lo])
        if s_target > seg[hi]:
            k = next((k for k in range(hi - 1, lo - 1, -1) if seg[hi] - seg[k] > 0.3), None)
            if k is None:
                return xy[hi]
            u = (xy[hi] - xy[k]) / (seg[hi] - seg[k])
            return xy[hi] + u * (s_target - seg[hi])
        return np.array([np.interp(s_target, seg[lo:hi + 1], xy[lo:hi + 1, 0]),
                         np.interp(s_target, seg[lo:hi + 1], xy[lo:hi + 1, 1])])

    a, b = n, len(d) - 1 - n
    out = xy.copy()
    for k in range(a):                       # đầu track: lùi từ khung a đúng quãng đường theo tốc độ
        out[k] = place(seg[a] - (vint[a] - vint[k]), 0, a)
    for k in range(b + 1, len(d)):           # cuối track: tiến từ khung b
        out[k] = place(seg[b] + (vint[k] - vint[b]), b, len(d) - 1)
    d["x"], d["y"] = out[:, 0], out[:, 1]
    return d


def entity_tracks(lg: dict, trk, repair: bool = False) -> dict[str, dict]:
    """Quỹ đạo log của Ego, Actor, Obstacle (cut-out, R58) và tối đa 5 xe nền trong cửa sổ [f0, f1] (t tính từ f0).

    `repair=True`: xe và người đi bộ được dựng lại 10 khung đầu/cuối track (`repair_track_edges`).
    """
    f0, f1 = lg["f0"], lg["f1"]
    out = {}

    def pack(tid, kind):
        return pack_track(trk, tid, kind, f0, f1, repair)

    out["Ego"] = pack(lg["ego_id"], "car")
    out["Actor"] = pack(lg["actor_id"], "pedestrian" if lg["event_type"] == "pedestrian_crossing" else "car")
    named = {lg["ego_id"], lg["actor_id"]}
    if lg.get("obstacle_id") is not None:
        out["Obstacle"] = pack(lg["obstacle_id"], "car")
        named.add(lg["obstacle_id"])
    e0 = np.array([out["Ego"]["x"][0], out["Ego"]["y"][0]])
    need = f1 - f0 + 1
    cands = []
    at0 = trk[trk.timestep == f0]
    for tid, g in at0.groupby("track_id"):
        if tid in named:
            continue
        r = g.iloc[0]
        if r.object_type not in ("vehicle", "bus") or r.category == 0:
            continue
        d = series(trk, tid, f0, f1)
        if len(d) < need:            # chỉ xe có mặt suốt cửa sổ: esmini giữ thực thể từ đầu tới cuối
            continue
        dist = float(np.hypot(r.x - e0[0], r.y - e0[1]))
        if dist <= BG_RADIUS:
            cands.append((dist, tid))
    for i, (_, tid) in enumerate(sorted(cands)[:MAX_BG]):
        out[f"Bg{i + 1}"] = pack(tid, "car")
    return out


def pack_track(trk, tid, kind: str, f0: int, f1: int, repair: bool = False) -> dict:
    """Quỹ đạo một track trong [f0, f1] (t tính từ f0); `repair`: dựng lại 10 khung đầu/cuối (`repair_track_edges`)."""
    if repair:
        d = repair_track_edges(series(trk, tid, 0, 10 ** 6)).loc[f0:f1]
    else:
        d = series(trk, tid, f0, f1)
    return dict(track_id=str(tid), kind=kind, t=((d.index.values - f0) / 10).round(2).tolist(),
                x=d.x.values.round(3).tolist(), y=d.y.values.round(3).tolist(),
                h=d.heading.values.round(4).tolist(), v=d.speed_rep.values.round(3).tolist())


def background_pedestrians(lg: dict, trk, ego: dict, repair: bool = False) -> dict[str, dict]:
    """Người đi bộ nền của bản c2 (R55): người đi bộ khác Actor xuất hiện trong `BG_PED_START_S` đầu cửa sổ [f0, f1]
    (AV2 thường bắt đầu track người đi bộ từ khung thứ hai) và có mặt ở ít nhất `BG_PED_PRESENCE` số khung, có lúc cách Ego (cùng thời điểm, `ego` là quỹ đạo Ego của `entity_tracks`) ≤
    `BG_PED_RADIUS`; gần nhất trước, tối đa `MAX_BG_PED`. Không lọc `object_category`: AV2 gắn phần lớn người đi bộ là
    track fragment (0), detector cũng không lọc người đi bộ theo category. Trả {"BgPed1": track, ...}."""
    f0, f1 = lg["f0"], lg["f1"]
    need = f1 - f0 + 1
    ego_at = {int(round(t * 10)) + f0: (x, y) for t, x, y in zip(ego["t"], ego["x"], ego["y"])}
    cands = []
    win = trk[trk.timestep.between(f0, f1) & (trk.object_type == "pedestrian")]
    for tid in win.track_id.unique():
        if tid in (lg["ego_id"], lg["actor_id"]):
            continue
        d = series(trk, tid, f0, f1)
        # esmini giữ thực thể từ đầu tới cuối cửa sổ: người đi bộ phải có gần suốt cửa sổ
        if len(d) < BG_PED_PRESENCE * need or d.index[0] > f0 + round(BG_PED_START_S * 10):
            continue
        dist = [math.hypot(px - ego_at[f][0], py - ego_at[f][1])
                for f, px, py in zip(d.index.values, d.x.values, d.y.values) if f in ego_at]
        if dist and min(dist) <= BG_PED_RADIUS:
            cands.append((min(dist), tid))
    return {f"BgPed{i + 1}": pack_track(trk, tid, "pedestrian", f0, f1, repair)
            for i, (_, tid) in enumerate(sorted(cands)[:MAX_BG_PED])}


# ---------------------------------------------------------------- reference line

def resample(xy: np.ndarray, step: float) -> np.ndarray:
    seg = np.hypot(*np.diff(xy, axis=0).T)
    keep = np.concatenate(([True], seg > 1e-3))
    xy = xy[keep]
    s = np.concatenate(([0.0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))))
    if s[-1] < step:
        return xy[[0, -1]] if len(xy) > 1 else xy
    n = int(s[-1] // step) + 1
    ss = np.linspace(0, s[-1], n)
    return np.c_[np.interp(ss, s, xy[:, 0]), np.interp(ss, s, xy[:, 1])]


def smooth_path(xy: np.ndarray, passes: int = 3) -> np.ndarray:
    out = xy.copy()
    for _ in range(passes):
        out[1:-1] = (out[:-2] + 2 * out[1:-1] + out[2:]) / 4
    return out


def ego_reference(trk, ego_id: str, mp, min_len: float = 15.0) -> np.ndarray:
    """Đường đi của ego (cả log, không chỉ cửa sổ), làm mượt, lấy mẫu mỗi 2 m.

    Ego đi quá ngắn (dừng gần như cả log) thì nối centerline làn của ego theo successor.
    """
    d = trk[trk.track_id == ego_id].sort_values("timestep")
    xy = d[["x", "y"]].values
    moving = xy[d.speed_pos.values > 0.3]          # lúc đứng yên vị trí dao động: bỏ để không gãy đường
    path = resample(moving, 1.0) if len(moving) > 1 else moving
    length = float(np.hypot(*np.diff(path, axis=0).T).sum()) if len(path) > 1 else 0.0
    if length >= min_len:
        return smooth_path(path, passes=1)
    lid, *_ = lane_info(mp, float(xy[0, 0]), float(xy[0, 1]), float(d.heading.iloc[0]))
    if lid is None:
        h = float(d.heading.iloc[0])
        return np.array([xy[0] - 20 * np.array([np.cos(h), np.sin(h)]), xy[0] + 20 * np.array([np.cos(h), np.sin(h)])])
    chain, cur, seen = [mp["lanes"][lid]["cl"]], lid, {lid}
    for _ in range(6):
        nxt = [s for s in mp["lanes"][cur]["succ"] if s in mp["lanes"] and s not in seen]
        if not nxt:
            break
        cur = nxt[0]
        seen.add(cur)
        chain.append(mp["lanes"][cur]["cl"])
    return smooth_path(resample(np.vstack(chain), 2.0))


def extend(path: np.ndarray, back: float, fwd: float) -> np.ndarray:
    h0 = math.atan2(*(path[1] - path[0])[::-1])
    h1 = math.atan2(*(path[-1] - path[-2])[::-1])
    pre = path[0] - back * np.array([math.cos(h0), math.sin(h0)])
    post = path[-1] + fwd * np.array([math.cos(h1), math.sin(h1)])
    return np.vstack([pre, path, post])


class RefLine:
    """Chuỗi cung tròn nối tiếp tiếp tuyến (G1) đi qua các điểm của polyline: đường tham chiếu OpenDRIVE."""

    def __init__(self, pts: np.ndarray, step: float = 1.0):
        pts = resample(pts, step)
        self.geoms = []          # (s, x, y, hdg, length, curvature)
        h = math.atan2(pts[1, 1] - pts[0, 1], pts[1, 0] - pts[0, 0])
        s = 0.0
        for a, b in zip(pts[:-1], pts[1:]):
            chord = b - a
            c = float(np.hypot(*chord))
            phi = wrap(math.atan2(chord[1], chord[0]) - h)
            if abs(phi) < 1e-6:
                k, length = 0.0, c
            else:
                k = 2 * math.sin(phi) / c
                length = 2 * phi / k
            self.geoms.append((s, float(a[0]), float(a[1]), h, length, k))
            s += length
            h = float(wrap(h + 2 * phi))
        self.length = s
        ss = np.arange(0.0, s, 0.25)
        self.s = np.append(ss, s)
        self.xyh = np.array([self.at(v) for v in self.s])

    def at(self, s: float):
        i = max(0, min(len(self.geoms) - 1, int(np.searchsorted([g[0] for g in self.geoms], s, side="right") - 1)))
        s0, x, y, h, length, k = self.geoms[i]
        ds = min(max(s - s0, 0.0), length)
        if abs(k) < 1e-9:
            return x + ds * math.cos(h), y + ds * math.sin(h), h
        return (x + (math.sin(h + k * ds) - math.sin(h)) / k,
                y - (math.cos(h + k * ds) - math.cos(h)) / k, float(wrap(h + k * ds)))

    def project(self, x: float, y: float):
        """(s, t, hướng đường) của điểm; t dương về bên trái."""
        d = np.hypot(self.xyh[:, 0] - x, self.xyh[:, 1] - y)
        i = int(d.argmin())
        lo, hi = max(i - 1, 0), min(i + 1, len(self.s) - 1)
        ss = np.linspace(self.s[lo], self.s[hi], 41)
        pts = np.array([self.at(v) for v in ss])
        j = int(np.hypot(pts[:, 0] - x, pts[:, 1] - y).argmin())
        px, py, h = pts[j]
        t = -(x - px) * math.sin(h) + (y - py) * math.cos(h)
        return float(ss[j]), float(t), float(h)

    def offset_line(self, t: float) -> list[list[float]]:
        return [[round(x - t * math.sin(h), 3), round(y + t * math.cos(h), 3)] for x, y, h in self.xyh[::4]]


def geometry_xml(ref) -> str:
    """planView của RefLine (cung tròn) hoặc HermiteRef (paramPoly3)."""
    if isinstance(ref, HermiteRef):
        return "".join(
            f'<geometry s="{s:.4f}" x="{x:.4f}" y="{y:.4f}" hdg="{h:.6f}" length="{ln:.4f}">'
            f'<paramPoly3 aU="0" bU="{bu:.6f}" cU="{cu:.6f}" dU="{du:.6f}" aV="0" bV="{bv:.6f}" cV="{cv:.6f}" '
            f'dV="{dv:.6f}" pRange="normalized"/></geometry>'
            for s, x, y, h, ln, (bu, cu, du, bv, cv, dv) in ref.geoms)
    return "".join(
        f'<geometry s="{s:.4f}" x="{x:.4f}" y="{y:.4f}" hdg="{h:.6f}" length="{ln:.4f}">'
        + ("<line/>" if abs(k) < 1e-9 else f'<arc curvature="{k:.8f}"/>') + "</geometry>"
        for s, x, y, h, ln, k in ref.geoms)


class HermiteRef(RefLine):
    """Đường tham chiếu gồm các đoạn paramPoly3 (Hermite bậc ba). Hướng tại mỗi điểm lấy từ polyline đã
    làm mượt; mỗi đoạn khớp vị trí và hướng hai đầu nên không tích lũy sai số như chuỗi cung tròn."""

    SAMPLES = 24

    def __init__(self, pts: np.ndarray, step: float = 2.0):
        pts = resample(np.asarray(pts, float), step)
        if len(pts) > 2:
            pts = smooth_path(pts, passes=1)
        d = np.gradient(pts, axis=0)
        hd = np.arctan2(d[:, 1], d[:, 0])
        self.geoms, dense, s = [], [], 0.0
        for (p0, p1, h0, h1) in zip(pts[:-1], pts[1:], hd[:-1], hd[1:]):
            c, sn = math.cos(-h0), math.sin(-h0)
            dx, dy = p1 - p0
            loc = np.array([dx * c - dy * sn, dx * sn + dy * c])
            chord = float(np.hypot(*loc))
            dh = float(wrap(h1 - h0))
            t0 = np.array([chord, 0.0])
            t1 = chord * np.array([math.cos(dh), math.sin(dh)])
            cc, dd = -2 * t0 - t1 + 3 * loc, t0 + t1 - 2 * loc
            p = np.linspace(0, 1, self.SAMPLES + 1)
            u = t0[0] * p + cc[0] * p ** 2 + dd[0] * p ** 3
            v = t0[1] * p + cc[1] * p ** 2 + dd[1] * p ** 3
            seg = np.hypot(np.diff(u), np.diff(v))
            length = float(seg.sum())
            xs = p0[0] + u * math.cos(h0) - v * math.sin(h0)
            ys = p0[1] + u * math.sin(h0) + v * math.cos(h0)
            du_ = t0[0] + 2 * cc[0] * p + 3 * dd[0] * p ** 2
            dv_ = t0[1] + 2 * cc[1] * p + 3 * dd[1] * p ** 2
            hh = h0 + np.arctan2(dv_, du_)
            ss = s + np.concatenate(([0.0], np.cumsum(seg)))
            dense.append(np.c_[ss, xs, ys, hh][:-1])
            self.geoms.append((s, float(p0[0]), float(p0[1]), float(h0), length,
                               (t0[0], cc[0], dd[0], t0[1], cc[1], dd[1])))
            s += length
        last = pts[-1]
        dense.append(np.array([[s, last[0], last[1], hd[-1]]]))
        dense = np.vstack(dense)
        self.length = s
        self._dense = dense
        self.s = dense[:, 0]
        self.xyh = dense[:, 1:]

    def extend(self, length: float, step: float = 0.25) -> None:
        """Nối thêm một đoạn thẳng dài `length` theo hướng ở cuối (paramPoly3 bậc 1)."""
        x, y, h = self.at(self.length)
        self.geoms.append((self.length, x, y, h, length, (length, 0.0, 0.0, 0.0, 0.0, 0.0)))
        ds = np.arange(step, length + 1e-9, step)
        ext = np.c_[self.length + ds, x + ds * math.cos(h), y + ds * math.sin(h), np.full(len(ds), h)]
        self._dense = np.vstack([self._dense, ext])
        self.length += length
        self.s = self._dense[:, 0]
        self.xyh = self._dense[:, 1:]

    def at(self, s: float):
        s = min(max(s, 0.0), self.length)
        x = float(np.interp(s, self.s, self.xyh[:, 0]))
        y = float(np.interp(s, self.s, self.xyh[:, 1]))
        i = min(int(np.searchsorted(self.s, s, side="right")) - 1, len(self.s) - 1)
        return x, y, float(self.xyh[max(i, 0), 2])


def write_xodr(path: Path, ref: RefLine, n_right: int, width: float, n_left: int = 0) -> None:
    """Một road, tham chiếu là mép trái làn cùng chiều; làn phải (-1..-n) cùng chiều ego, làn trái ngược chiều."""
    geo = "\n".join(
        f'      <geometry s="{s:.4f}" x="{x:.4f}" y="{y:.4f}" hdg="{h:.6f}" length="{length:.4f}">'
        + ("<line/>" if abs(k) < 1e-9 else f'<arc curvature="{k:.8f}"/>') + "</geometry>"
        for s, x, y, h, length, k in ref.geoms)

    def lanes(ids, side_mark):
        return "\n".join(
            f'          <lane id="{i}" type="driving" level="false"><link/>'
            f'<width sOffset="0" a="{width:.3f}" b="0" c="0" d="0"/>'
            f'<roadMark sOffset="0" type="{side_mark(i)}" weight="standard" color="standard" width="0.12"/></lane>'
            for i in ids)

    right = lanes(range(-1, -n_right - 1, -1), lambda i: "solid" if i == -n_right else "broken")
    left = lanes(range(n_left, 0, -1), lambda i: "solid" if i == n_left else "broken")
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<OpenDRIVE>
  <header revMajor="1" revMinor="5" name="ego_path_road" version="1.00"/>
  <road name="ego_path" length="{ref.length:.4f}" id="0" junction="-1">
    <link/>
    <planView>
{geo}
    </planView>
    <elevationProfile/>
    <lateralProfile/>
    <lanes>
      <laneSection s="0">
{"        <left>" + chr(10) + left + chr(10) + "        </left>" if n_left else ""}
        <center><lane id="0" type="none" level="false"><link/><roadMark sOffset="0" type="solid" weight="standard" color="standard" width="0.12"/></lane></center>
        <right>
{right}
        </right>
      </laneSection>
    </lanes>
  </road>
</OpenDRIVE>
"""
    path.write_text(xml, encoding="utf-8")


# ---------------------------------------------------------------- esmini + metrics

def simulate(xosc: Path, duration: float) -> dict[str, dict] | None:
    r = run_esmini(xosc, duration, ESMINI)
    if r["sim"] is None:
        return None
    sim = r["sim"]
    out = {}
    for name in sim["name"].dropna().unique():
        d = sim[sim.name == name].sort_values("time")
        out[str(name)] = dict(t=d.time.round(3).tolist(), x=d.x.round(3).tolist(), y=d.y.round(3).tolist(),
                              h=d.h.round(4).tolist(), v=d.speed.round(3).tolist())
    return dict(entities=out, sim_ok=r["sim_ok"], errors=r["errors"])


def _at(track: dict, t: np.ndarray):
    tt = np.asarray(track["t"])
    return np.c_[np.interp(t, tt, track["x"]), np.interp(t, tt, track["y"])]


def metrics(log: dict, sim: dict) -> dict:
    """So Ego–Actor: gần nhất (log, esmini) và lệch vị trí tương đối lớn nhất, trên mốc 0,1 s chung."""
    t_end = min(log["Ego"]["t"][-1], log["Actor"]["t"][-1], sim["Ego"]["t"][-1], sim["Actor"]["t"][-1])
    t_start = max(log["Ego"]["t"][0], log["Actor"]["t"][0])
    t = np.round(np.arange(t_start, t_end + 1e-6, 0.1), 2)
    rel_log = _at(log["Actor"], t) - _at(log["Ego"], t)
    rel_sim = _at(sim["Actor"], t) - _at(sim["Ego"], t)
    d_log, d_sim = np.hypot(*rel_log.T), np.hypot(*rel_sim.T)
    dev = np.hypot(*(rel_sim - rel_log).T)
    ego_err = np.hypot(*(_at(sim["Ego"], t) - _at(log["Ego"], t)).T)
    act_err = np.hypot(*(_at(sim["Actor"], t) - _at(log["Actor"], t)).T)
    i, j, k = int(d_log.argmin()), int(d_sim.argmin()), int(dev.argmax())
    along = {n: along_across(log[n], sim[n], t) for n in ("Ego", "Actor")}
    return dict(
        ego=along["Ego"], actor=along["Actor"],
        closest_log=dict(d=round(float(d_log[i]), 2), t=float(t[i])),
        closest_sim=dict(d=round(float(d_sim[j]), 2), t=float(t[j])),
        max_rel_dev=dict(d=round(float(dev[k]), 2), t=float(t[k])),
        rmse_rel=round(float(np.sqrt((dev ** 2).mean())), 2),
        max_ego_err=round(float(ego_err.max()), 2), max_actor_err=round(float(act_err.max()), 2),
    )


def _tangent(track: dict, t: np.ndarray) -> np.ndarray:
    """Hướng đi của quỹ đạo log tại `t`: hướng dịch chuyển (đường đi), đứng yên thì hướng thân xe."""
    tt = np.asarray(track["t"], float)
    x, y, h = (np.asarray(track[k], float) for k in ("x", "y", "h"))
    if len(tt) < 3:
        return np.interp(t, tt, np.unwrap(h))
    dx, dy = np.gradient(x, tt), np.gradient(y, tt)
    moving = np.hypot(dx, dy) > 0.5
    head = np.where(moving, np.arctan2(dy, dx), h)
    return np.interp(t, tt, np.unwrap(head))


def along_across(log_tr: dict, sim_tr: dict, t: np.ndarray) -> dict:
    """Lệch esmini so với log của một thực thể, tách theo hướng đi của log.

    Dọc (lon): + = esmini đi trước log. Ngang (lat): + = esmini lệch sang trái đường đi log. Trả max theo trị
    tuyệt đối (giữ dấu, kèm thời điểm) và RMSE của từng thành phần.
    """
    d = _at(sim_tr, t) - _at(log_tr, t)
    th = _tangent(log_tr, t)
    lon = d[:, 0] * np.cos(th) + d[:, 1] * np.sin(th)
    lat = -d[:, 0] * np.sin(th) + d[:, 1] * np.cos(th)
    out = {}
    for name, e in (("lon", lon), ("lat", lat)):
        i = int(np.abs(e).argmax())
        out[name] = dict(d=round(float(e[i]), 2), t=float(t[i]), rmse=round(float(np.sqrt((e ** 2).mean())), 2))
    return out


def straight_baseline_dev(lg: dict) -> float | None:
    """Lệch vị trí tương đối lớn nhất của generator hiện tại (đường thẳng), để đối chiếu."""
    import tempfile

    from scenariominer.pipeline_core.xosc_gen import ROAD_FILE_NAME, build_xosc, write_road

    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        write_road(d)
        p = d / "scenario.xosc"
        build_xosc(lg, road_file=ROAD_FILE_NAME).write_xml(str(p))
        r = run_esmini(p, lg["duration"], ESMINI)
    if r["sim"] is None:
        return None
    sim = r["sim"]
    e = sim[sim.name == "Ego"].set_index("time")
    a = sim[sim.name == "Actor"].set_index("time")
    t = np.asarray(lg["log_t"])
    rel = np.c_[np.interp(t, a.index, a.x) - np.interp(t, e.index, e.x),
                np.interp(t, a.index, a.y) - np.interp(t, e.index, e.y)]
    return round(float(np.hypot(*(rel - np.asarray(lg["log_rel"])).T).max()), 2)


def map_payload(raw_map: dict, origin, center: np.ndarray, radius: float = 110.0) -> dict:
    """Làn AV2 (đa giác) và vạch qua đường trong bán kính quanh tâm, để vẽ panel log."""
    ox, oy = origin
    lanes, crossings = [], []
    for v in raw_map["lane_segments"].values():
        left = [[p["x"] - ox, p["y"] - oy] for p in v["left_lane_boundary"]]
        right = [[p["x"] - ox, p["y"] - oy] for p in v["right_lane_boundary"]]
        pts = np.array(left + right)
        if np.hypot(*(pts - center).T).min() > radius:
            continue
        lanes.append(dict(poly=np.round(np.array(left + right[::-1]), 2).tolist(), inter=bool(v["is_intersection"])))
    for c in raw_map["pedestrian_crossings"].values():
        e1 = [[p["x"] - ox, p["y"] - oy] for p in c["edge1"]]
        e2 = [[p["x"] - ox, p["y"] - oy] for p in c["edge2"]]
        pts = np.array(e1 + e2)
        if np.hypot(*(pts - center).T).min() > radius:
            continue
        crossings.append(np.round(np.array(e1 + e2[::-1]), 2).tolist())
    return dict(lanes=lanes, crossings=crossings)


def load_cases() -> list[dict]:
    return json.loads(CASES_FILE.read_text(encoding="utf-8"))
