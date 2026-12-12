"""Prototype quét "rẽ trái cắt mặt" (LTAP/OD) và "cut-out" trên AV2 (chưa nối pipeline).

python scan.py <AV2 val dir> <out_dir> [--max N] [--workers K]
Ghi <out_dir>/ltap.csv và <out_dir>/cut_out.csv.

LTAP/OD: xe T rẽ trái qua giao lộ (đổi hướng 50–130° quanh đoạn trong làn giao lộ); xe S đi thẳng từ hướng đối
diện (hướng tới lệch hướng T trước khi rẽ 180° ± 35°, đổi hướng <= 25°); hai đường đi chạm nhau (cách <= nửa tổng
bề rộng + 0,5 m); PET = chênh thời gian hai xe qua điểm chạm (tâm xe, xấp xỉ).

Cut-out: xe L chạy trước xe E trên đường đi của E (|d| <= 1,2 m, cùng hướng) >= 1 s rồi rời đường đi
(|d| >= nửa tổng bề rộng + 0,3 m, dịch ngang >= 1,5 m) trong khi E giữ làn (làn bản đồ nối tiếp); lúc L rời,
phía trước trên đường đi của E có xe O đứng yên / chậm (v <= max(2 m/s; 0,5 v_E)) ở xa hơn L; TTC của E tới O.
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
from scenariominer.pipeline_core.cutin_path import _follows, _project_many  # noqa: E402

NF = 110
DT = 0.1
VEH = D.DETECTOR_CFG["VEH_TYPES"]
DIMS = D.DETECTOR_CFG["VEH_DIMS"]
LANE_TYPES = ("VEHICLE", "BUS")

LT = dict(INTER_MIN=5, SIDE=15, TURN_LO=50.0, TURN_HI=130.0, OPP_TOL=35.0, S_STRAIGHT=25.0,
          CONF_MARGIN=0.5, S_V_MIN=3.0, PET_MAX=5.0)
CO = dict(E_V_MIN=4.0, IN_D=1.2, ALIGN=30.0, IN_MIN=10, EXIT_WITHIN=30, OUT_MARGIN=0.3, MOVE=1.5,
          LOOK=80.0, EXT=80.0, O_V_ABS=2.0, O_V_REL=0.5, O_WINDOW=10, TTC_MAX=6.0, HOPS=8)


def circ_mean(a):
    a = a[np.isfinite(a)]
    return float(np.arctan2(np.sin(a).mean(), np.cos(a).mean())) if len(a) else np.nan


class Tr:
    """mảng theo frame 0..109 (NaN nếu không có)."""

    def __init__(self, g):
        self.id = str(g.track_id.iloc[0])
        self.type = g.object_type.iloc[0]
        self.cat = int(g.category.iloc[0])
        self.L, self.W = DIMS.get(self.type, DIMS["vehicle"])
        f = g.timestep.to_numpy(int)
        self.X, self.Y, self.V, self.H, self.B = (np.full(NF, np.nan) for _ in range(5))
        self.X[f], self.Y[f] = g.x.to_numpy(float), g.y.to_numpy(float)
        self.V[f] = g.speed_pos.to_numpy(float)
        self.B[f] = g.heading.to_numpy(float)
        if len(f) >= 3:
            t = f * DT
            self.H[f] = np.arctan2(np.gradient(g.y.to_numpy(float), t), np.gradient(g.x.to_numpy(float), t))
        self.H[~(self.V >= 1.0)] = np.nan   # hướng chuyển động chỉ tin khi xe chạy
        self.ok = np.isfinite(self.X)

    def xy(self, idx=None):
        idx = np.where(self.ok)[0] if idx is None else idx
        return np.c_[self.X[idx], self.Y[idx]], idx


def scene_tracks(trk):
    out = {}
    for tid, g in trk.groupby("track_id"):
        if g.object_type.iloc[0] in VEH and int(g.category.iloc[0]) >= 1 and len(g) >= 10:
            out[str(tid)] = Tr(g.sort_values("timestep"))
    return out


# --- LTAP/OD ---------------------------------------------------------------------------------------
def longest_run(mask):
    best, cur, start = (None, None), 0, 0
    bl = 0
    for i, b in enumerate(list(mask) + [False]):
        if b:
            if cur == 0:
                start = i
            cur += 1
        else:
            if cur > bl:
                bl, best = cur, (start, i - 1)
            cur = 0
    return best, bl


def ltap(tracks, inter_polys, sid):
    rows = []
    for T in tracks.values():
        xy, idx = T.xy()
        if len(idx) < 30:
            continue
        inside = np.zeros(NF, bool)
        for p in inter_polys:
            inside[idx] |= p.contains_points(xy)
        (a, b), n = longest_run(inside)
        if n < LT["INTER_MIN"]:
            continue
        hb = circ_mean(T.H[max(0, a - LT["SIDE"]):a + 3])
        ha = circ_mean(T.H[max(0, b - 2):b + LT["SIDE"] + 1])
        if not (np.isfinite(hb) and np.isfinite(ha)):
            continue
        turn = np.degrees(D.wrap(ha - hb))
        if not (LT["TURN_LO"] <= turn <= LT["TURN_HI"]):
            continue
        ti = np.arange(max(0, a - 5), min(NF, b + 6))
        ti = ti[T.ok[ti]]
        txy = np.c_[T.X[ti], T.Y[ti]]
        for S in tracks.values():
            if S.id == T.id:
                continue
            sxy, si = S.xy()
            if len(si) < 10:
                continue
            dm = np.hypot(txy[:, None, 0] - sxy[None, :, 0], txy[:, None, 1] - sxy[None, :, 1])
            k = np.unravel_index(np.argmin(dm), dm.shape)
            if dm[k] > (T.W + S.W) / 2 + LT["CONF_MARGIN"]:
                continue
            i, j = int(ti[k[0]]), int(si[k[1]])
            hs = circ_mean(S.H[max(0, j - LT["SIDE"]):j + 1])
            if not np.isfinite(hs) or abs(np.degrees(D.wrap(hs - hb - np.pi))) > LT["OPP_TOL"]:
                continue
            hs2 = circ_mean(S.H[j:j + LT["SIDE"] + 1])
            if np.isfinite(hs2) and abs(np.degrees(D.wrap(hs2 - hs))) > LT["S_STRAIGHT"]:
                continue
            vmax = np.nanmax(S.V[max(0, j - LT["SIDE"]):j + 1])
            if not vmax >= LT["S_V_MIN"]:
                continue
            pet = (j - i) * DT
            if abs(pet) > LT["PET_MAX"]:
                continue
            seg = S.V[max(0, j - 30):j + 1]
            rows.append(dict(
                scenario_id=sid, turner_id=T.id, straight_id=S.id, turner_is_av=T.id == "AV",
                straight_is_av=S.id == "AV", turn_deg=round(turn, 1), f_turner=i, f_straight=j,
                pet_s=round(pet, 1), turner_first=pet > 0, conflict_d=round(float(dm[k]), 2),
                v_turner=round(float(T.V[i]), 2), v_straight=round(float(S.V[j]), 2),
                v_straight_max=round(float(vmax), 2), v_straight_min_before=round(float(np.nanmin(seg)), 2),
                near_edge=D.near_edge(min(i, j), max(i, j)),
            ))
    return rows


# --- Cut-out ---------------------------------------------------------------------------------------
def cut_out(tracks, mp, sid):
    graph = {k: v["succ"] for k, v in mp["lanes"].items()}
    rows = []
    for E in tracks.values():
        exy, ei = E.xy()
        if len(ei) < 20 or not np.nanmax(E.V) >= CO["E_V_MIN"]:
            continue
        hl = E.H[ei[-1]] if np.isfinite(E.H[ei[-1]]) else E.B[ei[-1]]
        path = np.vstack([exy, exy[-1] + CO["EXT"] * np.array([np.cos(hl), np.sin(hl)])])
        scum = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
        sE = np.full(NF, np.nan)
        sE[ei] = scum[:len(ei)]
        others = []
        for O in tracks.values():
            if O.id == E.id:
                continue
            both = np.where(E.ok & O.ok)[0]
            if len(both) < 10:
                continue
            pts = np.c_[O.X[both], O.Y[both]]
            s, d, tang = _project_many(path, scum, pts, sE[both] - 5, sE[both] + CO["LOOK"])
            lon = s - sE[both]
            S_ = np.full(NF, np.nan)
            Dd = np.full(NF, np.nan)
            A = np.full(NF, np.nan)
            S_[both], Dd[both] = lon, d
            A[both] = np.abs(D.wrap(O.H[both] - tang))
            others.append((O, S_, Dd, A))
        for L, lonL, dL, aL in others:
            inp = (lonL > 0) & (np.abs(dL) <= CO["IN_D"]) & (aL <= np.radians(CO["ALIGN"]))
            out = np.abs(dL) >= (E.W + L.W) / 2 + CO["OUT_MARGIN"]
            for s0, e0 in D.runs(inp, CO["IN_MIN"]):
                xs = [f for f in range(e0 + 1, min(NF, e0 + 1 + CO["EXIT_WITHIN"])) if out[f]]
                if not xs:
                    continue
                x = xs[0]
                x5 = min(x + 5, NF - 1)
                if not (np.isfinite(dL[x5]) and abs(dL[x5] - dL[e0]) >= CO["MOVE"]):
                    continue
                vE = E.V[x]
                if not vE >= CO["E_V_MIN"]:
                    continue
                # E giữ làn: làn trước lúc rời và 1 s sau nối tiếp nhau
                f1, f2 = e0, min(x + 10, NF - 1)
                if not (E.ok[f1] and E.ok[f2]):
                    continue
                ln, _ = D.assign_lanes(np.array([[E.X[f1], E.Y[f1]], [E.X[f2], E.Y[f2]]]),
                                       np.array([E.B[f1], E.B[f2]]), mp)
                keep = ln[0] is not None and ln[1] is not None and (
                    ln[0] == ln[1] or _follows(ln[0], ln[1], graph, CO["HOPS"]))
                best = None
                for O, lonO, dO, _aO in others:
                    if O.id == L.id:
                        continue
                    for f in range(x, min(NF, x + CO["O_WINDOW"] + 1)):
                        if not (np.isfinite(lonO[f]) and np.isfinite(lonL[e0])):
                            continue
                        if abs(dO[f]) > CO["IN_D"] or lonO[f] <= lonL[e0]:
                            continue
                        vO = O.V[f]
                        if not vO <= max(CO["O_V_ABS"], CO["O_V_REL"] * E.V[f]):
                            continue
                        gap = lonO[f] - (E.L + O.L) / 2
                        clos = E.V[f] - vO
                        if clos <= 0.1:
                            continue
                        ttc = max(gap, 0) / clos
                        if ttc <= CO["TTC_MAX"] and (best is None or ttc < best[1]):
                            best = (O.id, ttc, gap, vO, f)
                if best is None:
                    continue
                rows.append(dict(
                    scenario_id=sid, ego_id=E.id, cutout_id=L.id, obstacle_id=best[0], ego_is_av=E.id == "AV",
                    f_in_end=e0, f_exit=x, in_dur_s=round((e0 - s0 + 1) * DT, 1), lat_move=round(abs(dL[x5] - dL[e0]), 2),
                    ego_keeps_lane=keep, v_ego=round(float(vE), 2), v_obstacle=round(float(best[3]), 2),
                    gap_m=round(float(best[2]), 1), ttc_s=round(float(best[1]), 2), f_ttc=best[4],
                    near_edge=D.near_edge(s0, best[4]),
                ))
                break   # một event mỗi cặp (E, L)
    return rows


def scan_scene(sdir: Path):
    try:
        df, m = D.load_scenario(sdir)
    except D.SceneReadError:
        return [], []
    origin = D.get_origin(df)
    trk = D.preprocess_tracks(df, origin)
    trk["track_id"] = trk.track_id.astype(str)
    mp = D.build_map(m, origin)
    tracks = scene_tracks(trk)
    inter = [ln["poly"] for ln in mp["lanes"].values() if ln["inter"] and ln["type"] in LANE_TYPES]
    return ltap(tracks, inter, sdir.name), cut_out(tracks, mp, sdir.name)


def write(rows, path):
    keys = list(rows[0].keys()) if rows else ["scenario_id"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("out")
    ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    dirs = sorted(p for p in Path(a.root).iterdir() if p.is_dir())
    if a.max:
        dirs = dirs[:a.max]
    lt, co = [], []
    with ProcessPoolExecutor(a.workers) as ex:
        for i, (r1, r2) in enumerate(ex.map(scan_scene, dirs, chunksize=8)):
            lt += r1
            co += r2
            if (i + 1) % 500 == 0:
                print(f"{i + 1}/{len(dirs)} scenes, ltap {len(lt)}, cut_out {len(co)}", flush=True)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    write(lt, out / "ltap.csv")
    write(co, out / "cut_out.csv")
    print(f"done: {len(dirs)} scenes, ltap {len(lt)}, cut_out {len(co)}")


if __name__ == "__main__":
    main()
