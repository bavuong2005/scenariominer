# ruff: noqa: N806
"""Bước 2: từ events.jsonl dựng mọi thứ cần để gán nhãn và train.

    python build_cases.py <thư mục val> <thư mục tạm>/events.jsonl [--out ml_labeling/cases] [--workers 8] [--features-only]

Ra (trong --out):
  cases.csv       danh sách ca: case_id, loại, phần, log, thời gian, train/test
  features.csv    đặc trưng của từng ca (cho notebook train)
  provenance.csv  ca nào do detector 4.4.0 báo, ca nào do lượt nới lỏng. NGƯỜI VÀ AGENT GÁN NHÃN KHÔNG MỞ FILE NÀY.
  cards/part_k/*.md   thẻ số liệu cho agent đọc, mỗi file tối đa 20 ca
  viz/<loại>.zip      dữ liệu hình cho trang label.html
"""
import argparse
import csv
import hashlib
import json
import math
import os
import sys
import warnings
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parent / "apps" / "api"))
warnings.filterwarnings("ignore")

CODE = {"cut_in": "CI", "hard_braking": "HB", "pedestrian_crossing": "PC", "oncoming_intrusion": "OI", "cut_out": "CO"}
NAME = {"cut_in": "Cut-in", "hard_braking": "Phanh gấp", "pedestrian_crossing": "Người đi bộ",
        "oncoming_intrusion": "Xe ngược chiều lấn làn", "cut_out": "Cut-out"}
ROLES = {"cut_in": ("xe chen", "xe bị chen"), "hard_braking": ("xe phanh", "xe sau"),
         "pedestrian_crossing": ("người đi bộ", "xe"), "oncoming_intrusion": ("xe lấn làn", "xe đối diện"),
         "cut_out": ("xe tách ra", "xe theo sau")}
BATCH = 20
NF = 110


def split_of(scene):
    """20 % log làm test, cố định theo tên log để mọi người cùng một cách chia"""
    return "test" if int(hashlib.md5(scene.encode()).hexdigest(), 16) % 5 == 0 else "train"


# --- số liệu cho thẻ và đặc trưng ---------------------------------------------------------------------
class Scene:
    def __init__(self, sdir):
        from scenariominer.pipeline_core import detect as d
        self.d = d
        df, m = d.load_scenario(sdir)
        origin = d.get_origin(df)
        self.trk = d.preprocess_tracks(df, origin)
        self.trk["track_id"] = self.trk.track_id.astype(str)
        self.mp = d.build_map(m, origin)
        self.groups = {k: g.sort_values("timestep") for k, g in self.trk.groupby("track_id")}
        self._t = {}

    def t(self, tid):
        from scenariominer.pipeline_core.ml_features import Track
        tid = str(tid)
        if tid not in self._t:
            self._t[tid] = Track(self.groups[tid], self.mp)
        return self._t[tid]

    def along(self, base, other, back=80.0, ahead=80.0):
        """vị trí của `other` theo đường đi thật của `base` (nối thẳng hai đầu): hở cản-cản dọc (+ phía trước),
        lệch ngang (+ bên trái), lệch hướng (độ); mảng theo khung 0..109"""
        import numpy as np
        from scenariominer.pipeline_core.cutin_path import _project_many
        b, o = self.t(base), self.t(other)
        f = b.f
        xy = np.c_[b.x[f], b.y[f]]
        h0, h1 = b.yaw[f[0]], b.yaw[f[-1]]
        path = np.vstack([xy[0] - back * np.array([np.cos(h0), np.sin(h0)]), xy,
                          xy[-1] + ahead * np.array([np.cos(h1), np.sin(h1)])])
        cum = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
        s = np.full(NF, np.nan)
        s[f] = cum[1:-1]
        fr = np.where(b.has & o.has)[0]
        out = [np.full(NF, np.nan) for _ in range(3)]
        if len(fr):
            sc, dd, tang = _project_many(path, cum, np.c_[o.x[fr], o.y[fr]], s[fr] - back, s[fr] + ahead)
            half_o = 0.3 if o.type == "pedestrian" else o.L / 2
            lon = sc - s[fr]
            out[0][fr] = np.sign(lon) * np.maximum(np.abs(lon) - b.L / 2 - half_o, 0)
            out[1][fr] = dd
            out[2][fr] = np.degrees(np.abs(self.d.wrap(o.yaw[fr] - tang)))
        return out


def num(v, nd=1):
    return "-" if v is None or not math.isfinite(v) else f"{v:.{nd}f}"


SHORT = {   # tên cột ngắn trong thẻ; nghĩa đầy đủ ghi một lần ở đầu mỗi file
    "cut_in": "t v_chen v_bichen truoc lech goc lan_chen lan_bichen ngang_chen ngang_bichen",
    "hard_braking": "t v_do v_vitri a_do a_vitri v_sau cach lech giay ttc",
    "pedestrian_crossing": "t v_nguoi cho v_xe truoc lech toi_sau",
    "oncoming_intrusion": "t v_lan lan sau v_doidien truoc lech goc gap_sau",
    "cut_out": "t v_sau v_tach tach_truoc tach_lech v_can can_truoc can_lech toi_sau lan_sau lan_tach lan_can",
}


def table(kind, rows):
    return "```\n" + "\n".join([SHORT[kind].replace(" ", ",")] + [",".join(x) for x in rows]) + "\n```"


def legend(kind, cols):
    return "\n".join(f"- `{a}`: {b}" for a, b in zip(SHORT[kind].split(), cols, strict=True))


def lane_names(sc, tids, frames):
    """tên ngắn A, B, C... cho các làn mà các xe đi qua, kèm câu mô tả quan hệ"""
    order = []
    for tid in tids:
        for f in frames:
            x = sc.t(tid).lane[f]
            if x is not None and x not in order:
                order.append(x)
    nm = {x: (chr(65 + i) if i < 26 else f"L{i}") for i, x in enumerate(order)}
    rel = []
    for x in order:
        ln = sc.mp["lanes"][x]
        for y in ln["succ"]:
            if y in nm:
                rel.append(f"{nm[x]} nối thẳng sang {nm[y]}")
        if ln["left"] in nm:
            rel.append(f"{nm[ln['left']]} kề bên trái {nm[x]}")
        if ln["inter"]:
            rel.append(f"{nm[x]} nằm trong giao lộ")
    return nm, "; ".join(rel) or "không có quan hệ"


def card_frames(tracks, t0, t1):
    """cả log (tình huống xảy ra lúc nào cũng tính), những lúc cả hai đối tượng có dữ liệu"""
    fr = {f for f in range(0, NF, 5) if f % 10 == 0 or t0 - 30 <= f <= t1 + 30}      # xa khoảng nghi ngờ thì 1 s một dòng
    if not any(t0 <= f <= t1 for f in fr):
        fr.add((t0 + t1) // 2)
    return [f for f in sorted(fr) if all(t.has[f] for t in tracks)]


def drift_series(t, f_ref):
    """quãng dịch ngang tích lũy so với hướng làn, tính từ khung f_ref (m, + trái)"""
    import numpy as np
    out = np.full(NF, np.nan)
    f = t.f
    ok = np.isfinite(t.ang[f])
    if ok.sum() < 5:
        return out
    ang = np.interp(f, f[ok], np.unwrap(t.ang[f][ok]))
    c = np.r_[0, np.cumsum(-np.diff(t.x[f]) * np.sin(ang[:-1]) + np.diff(t.y[f]) * np.cos(ang[:-1]))]
    out[f] = c - np.interp(f_ref, f, c)
    return out


def make_card(cid, ev, sc):
    import numpy as np
    kind, a, o = ev["event_type"], str(ev["actor_id"]), str(ev["other_id"])
    t0, t1 = int(ev["t_start"]), int(ev["t_end"])
    A, O = sc.t(a), sc.t(o)  # noqa: E741
    fr = card_frames((A, O), t0, t1)
    mark = [f"{f / 10:.1f}" + ("*" if t0 <= f <= t1 else "") for f in fr]
    ra, ro = ROLES[kind]
    head = f"## {cid}\n\nKhoảng nên xem trước {t0 / 10:.1f}–{t1 / 10:.1f} s (dòng có dấu *). {ra}: {A.type}; {ro}: {O.type}."
    notes = []
    if kind == "cut_in":
        nm, rel = lane_names(sc, [a, o], fr)
        gap, lat, dh = sc.along(o, a)
        da, do = drift_series(A, fr[0]), drift_series(O, fr[0])
        cols = ["t (s)", "v xe chen", "v xe bị chen", "xe chen trước đầu xe bị chen (m)", "lệch ngang khỏi đường đi xe bị chen (m)",
                "lệch hướng (độ)", "làn xe chen", "làn xe bị chen", "xe chen dịch ngang so với làn (m)",
                "xe bị chen dịch ngang so với làn (m)"]
        rows = [[mark[i], num(A.v[f]), num(O.v[f]), num(gap[f]), num(lat[f]), num(dh[f], 0), nm.get(A.lane[f], "-"),
                 nm.get(O.lane[f], "-"), num(da[f]), num(do[f])] for i, f in enumerate(fr)]
        notes.append(f"Quan hệ làn: {rel}.")
    elif kind == "hard_braking":
        gap, lat, _ = sc.along(a, o)
        with np.errstate(all="ignore"):
            g = np.where(gap < 0, -gap, np.nan)
            thw = g / np.maximum(O.v, 0.1)
            ttc = np.where(O.v - A.v > 0.1, g / (O.v - A.v), np.nan)
        cols = ["t (s)", "v xe phanh (đo)", "v xe phanh (theo vị trí)", "gia tốc (đo)", "gia tốc (theo vị trí)", "v xe sau",
                "xe sau cách đuôi (m)", "xe sau lệch ngang (m)", "cách nhau theo thời gian (s)", "TTC (s)"]
        rows = [[mark[i], num(A.v[f]), num(A.vp[f]), num(A.a[f]), num(A.ap[f]), num(O.v[f]), num(g[f]), num(lat[f]),
                 num(thw[f]), num(ttc[f])] for i, f in enumerate(fr)]
        seg = np.fmax(A.a[t0:t1 + 1], A.ap[t0:t1 + 1])
        notes.append(f"Phanh mạnh nhất trong khoảng có dấu *: {num(np.nanmin(seg) if np.isfinite(seg).any() else None)} m/s², "
                     f"kéo dài {(t1 - t0 + 1) / 10:.1f} s.")
    elif kind == "pedestrian_crossing":
        gap, lat, _ = sc.along(o, a)
        g = sc.groups[a]
        g = g[g.timestep.isin(fr)]
        xy = g[["x", "y"]].to_numpy(float)
        road, cw = np.zeros(len(g), bool), np.zeros(len(g), bool)
        for ln in sc.mp["lanes"].values():
            if ln["type"] in ("VEHICLE", "BUS"):
                road |= ln["poly"].contains_points(xy)
        for c in sc.mp["crossings"]:
            cw |= c.contains_points(xy)
        where = {int(f): ("vạch qua đường" if w else "lòng đường" if r else "ngoài đường")
                 for f, r, w in zip(g.timestep, road, cw)}
        with np.errstate(all="ignore"):
            ttc = np.where((gap > 0) & (O.v > 0.3), gap / O.v, np.nan)
        cols = ["t (s)", "v người", "người đang ở", "v xe", "người trước đầu xe (m, âm = đã qua)",
                "người lệch khỏi đường xe đi (m, + trái); đổi dấu nghĩa là người đã cắt qua đường xe đi", "xe tới chỗ người sau (s)"]
        rows = [[mark[i], num(A.v[f]), where.get(f, "-"), num(O.v[f]), num(gap[f]), num(lat[f]), num(ttc[f])]
                for i, f in enumerate(fr)]
    elif kind == "oncoming_intrusion":
        from scenariominer.pipeline_core.oncoming import _frames, _lanes
        wrong, mh, own, depth, _ = _frames(sc.groups[a].reset_index(drop=True), *_lanes(sc.mp, sc.d.DETECTOR_CFG),
                                           sc.d.DETECTOR_CFG)
        pos = {int(f): i for i, f in enumerate(sc.groups[a].timestep)}
        cols = ["t (s)", "v xe lấn", "xe lấn đang ở", "tâm xe lấn cách làn đúng chiều (m)", "v xe đối diện",
                "xe đối diện phía trước (m)", "xe đối diện lệch ngang (m)", "lệch hướng (độ)", "gặp nhau sau (s)"]
        rows = []
        for i, f in enumerate(fr):
            k = pos.get(f)
            if k is None:
                continue
            h = mh[k]
            dx, dy = O.x[f] - A.x[f], O.y[f] - A.y[f]
            lon, la = dx * np.cos(h) + dy * np.sin(h), -dx * np.sin(h) + dy * np.cos(h)
            dh = abs(sc.d.wrap(O.yaw[f] - h))
            clos = A.v[f] - O.v[f] * np.cos(dh)
            gp = lon - (A.L + O.L) / 2
            rows.append([mark[i], num(A.v[f]), "làn ngược chiều" if wrong[k] else "làn đúng chiều" if own[k] else "khác",
                         num(depth[k]), num(O.v[f]), num(gp), num(la), num(np.degrees(dh), 0),
                         num(gp / clos if gp > 0 and clos > 0.1 else None)])
    else:
        b = str(ev["obstacle_id"])
        B = sc.t(b)
        head += f" Xe cản phía trước: {B.type}."
        g1, l1, _ = sc.along(o, a)
        g2, l2, _ = sc.along(o, b)
        nm, rel = lane_names(sc, [a, o, b], fr)
        with np.errstate(all="ignore"):
            ttc = np.where((g2 > 0) & (O.v - B.v > 0.1), g2 / (O.v - B.v), np.nan)
        cols = ["t (s)", "v xe theo sau", "v xe tách", "xe tách phía trước (m)", "xe tách lệch ngang (m)", "v xe cản",
                "xe cản phía trước (m)", "xe cản lệch ngang (m)", "xe theo sau tới xe cản sau (s)", "làn xe theo sau",
                "làn xe tách", "làn xe cản"]
        rows = [[mark[i], num(O.v[f]), num(A.v[f]), num(g1[f]), num(l1[f]), num(B.v[f]), num(g2[f]), num(l2[f]),
                 num(ttc[f]), nm.get(O.lane[f], "-"), nm.get(A.lane[f], "-"), nm.get(B.lane[f], "-")]
                for i, f in enumerate(fr)]
        notes.append(f"Quan hệ làn: {rel}.")
    return head + "\n\n" + table(kind, rows) + ("\n\n" + " ".join(notes) if notes else "") + "\n", legend(kind, cols)


def make_features(ev, sc):
    from scenariominer.pipeline_core.candidate_filter import candidate_features      # cùng hàm với pipeline
    return candidate_features(ev, sc.trk, sc.mp)


def make_viz(cid, ev, sc):
    import numpy as np
    kind = ev["event_type"]
    role = {str(ev["actor_id"]): "a", str(ev["other_id"]): "o"}
    if ev.get("obstacle_id"):
        role[str(ev["obstacle_id"])] = "b"
    t0, t1 = int(ev["t_start"]), int(ev["t_end"])
    A = sc.t(ev["actor_id"])
    lo, hi = 0, NF - 1
    fr = [f for f in A.f if lo <= f <= hi]
    cx, cy = np.median(A.x[fr]), np.median(A.y[fr])
    q = lambda v, c: np.round((v - c) * 10).astype(int)   # noqa: E731  (đơn vị 0,1 m)
    centre = np.vstack([np.c_[sc.t(t).x, sc.t(t).y][lo:hi + 1] for t in role])
    centre = centre[np.isfinite(centre).all(1)][::5]

    def near(pts, r):
        return np.hypot(pts[:, None, 0] - centre[None, :, 0], pts[:, None, 1] - centre[None, :, 1]).min() <= r

    def thin(pts):
        keep = [0]
        for i in range(1, len(pts) - 1):
            p, n = pts[keep[-1]], pts[i + 1]
            d = n - p
            if abs(d[0] * (pts[i][1] - p[1]) - d[1] * (pts[i][0] - p[0])) / max(np.hypot(*d), 1e-6) > 0.08:
                keep.append(i)
        return pts[keep + [len(pts) - 1]]

    flat = lambda p: np.c_[q(p[:, 0], cx), q(p[:, 1], cy)].ravel().tolist()  # noqa: E731
    lanes = [[1 if ln["inter"] else 2 if ln["type"] == "BIKE" else 0, flat(thin(ln["L"])), flat(thin(ln["R"]))]
             for ln in sc.mp["lanes"].values() if near(np.vstack([ln["L"], ln["R"]]), 45)]
    cw = [flat(np.asarray(c.vertices)) for c in sc.mp["crossings"] if near(np.asarray(c.vertices), 45)]
    tracks = []
    for tid, g in sc.groups.items():
        g = g[(g.timestep >= lo) & (g.timestep <= hi)]
        if len(g) < 2 or (tid not in role and not near(g[["x", "y"]].to_numpy(float)[::4], 40)):
            continue
        st = 1 if tid in role else 2
        g = g.iloc[::st]
        if len(g) < 2:
            continue
        tracks.append(dict(r=role.get(tid, ""), k=str(g.object_type.iloc[0]), f=[int(x) for x in g.timestep],
                           x=q(g.x.to_numpy(), cx).tolist(), y=q(g.y.to_numpy(), cy).tolist(),
                           h=np.round(np.degrees(np.unwrap(g.heading.to_numpy()))).astype(int).tolist()))
    for t in tracks:      # khung liên tục thì chỉ ghi khung đầu và bước
        f = t["f"]
        st = f[1] - f[0]
        if all(f[i + 1] - f[i] == st for i in range(len(f) - 1)):
            t["f"] = [f[0], st]
            t["c"] = 1
    return dict(id=cid, type=kind, ev=[t0, t1], lo=int(lo), hi=int(hi), lanes=lanes, cw=cw, tracks=tracks)


def work(job):
    sdir, evs, only = job
    try:
        sc = Scene(sdir)
    except Exception as exc:  # noqa: BLE001
        return [dict(id=e["id"], error=f"{type(exc).__name__}: {exc}") for e in evs]
    out = []
    for e in evs:
        try:
            r = dict(id=e["id"], features=make_features(e, sc))
            if not only:
                r["card"], r["legend"] = make_card(e["id"], e, sc)
                r["viz"] = json.dumps(make_viz(e["id"], e, sc), separators=(",", ":"))
        except Exception as exc:  # noqa: BLE001
            r = dict(id=e["id"], error=f"{type(exc).__name__}: {exc}")
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("val", type=Path)
    ap.add_argument("events", type=Path)
    ap.add_argument("--out", type=Path, default=HERE / "cases")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--features-only", action="store_true")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    by_scene, cases = {}, []
    for line in open(a.events, encoding="utf-8"):
        r = json.loads(line)
        n = defaultdict(int)
        for e in sorted(r["events"], key=lambda e: (e["event_type"], e["t_start"], str(e["actor_id"]), str(e["other_id"]))):
            n[e["event_type"]] += 1
            e["id"] = f"{CODE[e['event_type']]}-{r['scene'][:8]}-{n[e['event_type']]}"
            e["scene"], e["part"] = r["scene"], r["part"]
            by_scene.setdefault(r["scene"], []).append(e)
            cases.append(e)
    jobs = [(a.val / s, evs, a.features_only) for s, evs in sorted(by_scene.items())]
    res = {}
    with ProcessPoolExecutor(a.workers) as ex:
        for i, rows in enumerate(ex.map(work, jobs, chunksize=4), 1):
            res.update({r["id"]: r for r in rows})
            if i % 500 == 0:
                print(f"{i}/{len(jobs)} log", flush=True)
    bad = {k: r["error"] for k, r in res.items() if "error" in r}
    print(len(cases), "ca,", len(bad), "lỗi", list(bad.items())[:5])
    cases = sorted((e for e in cases if e["id"] not in bad), key=lambda e: (list(CODE).index(e["event_type"]), e["scene"], e["id"]))

    def write(name, cols, rows):
        with open(a.out / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, cols, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)

    write("cases.csv", ["case_id", "event_type", "part", "log", "t_start", "t_end", "split"],
          [dict(case_id=e["id"], event_type=e["event_type"], part=e["part"], log=e["scene"], t_start=e["t_start"] / 10,
                t_end=e["t_end"] / 10, split=split_of(e["scene"])) for e in cases])
    write("provenance.csv", ["case_id", "nguon"], [dict(case_id=e["id"], nguon=e["nguon"]) for e in cases])
    cols = sorted({k for e in cases for k in res[e["id"]]["features"]})
    write("features.csv", ["case_id", *cols], [dict(case_id=e["id"], **res[e["id"]]["features"]) for e in cases])
    if a.features_only:
        return
    groups = defaultdict(list)
    for e in cases:
        groups[e["part"], e["event_type"]].append(e["id"])
    for old in (a.out / "cards").glob("part_*/*.md"):
        old.unlink()
    for (part, kind), ids in sorted(groups.items()):
        for b in range(0, len(ids), BATCH):
            p = a.out / "cards" / f"part_{part}" / f"{kind}_{b // BATCH + 1:03d}.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(f"# {NAME[kind]}, phần {part}, lô {b // BATCH + 1}\n\nNghĩa các cột:\n\n{res[ids[b]]['legend']}\n\n"
                         + "\n".join(res[i]["card"] for i in ids[b:b + BATCH]), encoding="utf-8", newline="\n")
    (a.out / "viz").mkdir(exist_ok=True)
    for kind in CODE:
        with zipfile.ZipFile(a.out / "viz" / f"{kind}.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for e in cases:
                if e["event_type"] == kind:
                    zi = zipfile.ZipInfo(e["id"] + ".json", (2026, 1, 1, 0, 0, 0))
                    zi.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(zi, res[e["id"]]["viz"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
