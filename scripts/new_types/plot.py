"""Vẽ ca LTAP / cut-out và ghép ảnh.

python plot.py <AV2 val dir> <csv> <out_dir> ltap|cut_out [--limit N]
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps" / "api"))
from scenariominer.pipeline_core import detect as D  # noqa: E402

COL = {"a": "#d62728", "b": "#2ca02c", "c": "#9467bd"}


def lanes(ax, mp, cx, cy, R):
    for ln in mp["lanes"].values():
        cl = ln["cl"]
        if np.all(np.hypot(cl[:, 0] - cx, cl[:, 1] - cy) > R + 20):
            continue
        poly = np.vstack([ln["L"], ln["R"][::-1]])
        ax.fill(poly[:, 0], poly[:, 1], color="#f3d9a4" if ln["inter"] else "#dddddd", alpha=0.6, lw=0.3, ec="#999")
        if len(cl) >= 2:
            k = min(len(cl) // 2, len(cl) - 2)
            d = cl[k + 1] - cl[k]
            d = d / max(np.hypot(*d), 1e-6) * 2.5
            ax.arrow(cl[k, 0], cl[k, 1], d[0], d[1], head_width=1.0, color="#555", lw=0.5)


def track(ax, trk, tid, color, label, mark_f=None):
    g = trk[trk.track_id == str(tid)].sort_values("timestep")
    ax.plot(g.x, g.y, color=color, lw=2, label=label, zorder=4)
    ax.scatter([g.x.iloc[0]], [g.y.iloc[0]], color=color, s=25, zorder=5)
    if mark_f is not None:
        r = g[g.timestep == int(mark_f)]
        if len(r):
            ax.scatter(r.x, r.y, color=color, marker="s", s=60, ec="k", zorder=6)
    return g


def draw(root, row, kind, out):
    df, m = D.load_scenario(root / row["scenario_id"])
    origin = D.get_origin(df)
    trk = D.preprocess_tracks(df, origin)
    trk["track_id"] = trk.track_id.astype(str)
    mp = D.build_map(m, origin)
    fig, ax = plt.subplots(figsize=(7, 7))
    if kind == "ltap":
        f = int(row["f_turner"])
        g1 = track(ax, trk, row["turner_id"], COL["a"], f"rẽ trái {row['turner_id']} ({row['turn_deg']}°)", f)
        track(ax, trk, row["straight_id"], COL["b"], f"đi thẳng {row['straight_id']}", int(row["f_straight"]))
        r = g1[g1.timestep == f].iloc[0]
        cx, cy = r.x, r.y
        title = (f"{row['scenario_id'][:8]} PET {row['pet_s']} s "
                 f"{'rẽ trước' if row['turner_first'] == 'True' else 'thẳng trước'} v_S {row['v_straight']}")
    else:
        f = int(row["f_exit"])
        ge = track(ax, trk, row["ego_id"], COL["b"], f"ego {row['ego_id']}", f)
        track(ax, trk, row["cutout_id"], COL["a"], f"cut-out {row['cutout_id']}", f)
        track(ax, trk, row["obstacle_id"], COL["c"], f"xe chậm/đứng {row['obstacle_id']}", int(row["f_ttc"]))
        r = ge[ge.timestep == f]
        r = r.iloc[0] if len(r) else ge.iloc[len(ge) // 2]
        cx, cy = r.x, r.y
        title = (f"{row['scenario_id'][:8]} TTC {row['ttc_s']} s gap {row['gap_m']} m v_E {row['v_ego']} "
                 f"giữ làn {row['ego_keeps_lane']}")
    R = 45
    lanes(ax, mp, cx, cy, R)
    snap = trk[(trk.timestep == f) & trk.object_type.isin(D.DETECTOR_CFG["VEH_TYPES"])]
    ax.scatter(snap.x, snap.y, s=10, c="#888", zorder=3)
    ax.set_xlim(cx - R, cx + R)
    ax.set_ylim(cy - R, cy + R)
    ax.set_aspect("equal")
    ax.legend(loc="upper right", fontsize=7)
    ax.set_title(title, fontsize=8)
    fig.savefig(out, dpi=80, bbox_inches="tight")
    plt.close(fig)


def sheets(pngs, prefix, W=330):
    for k in range(0, len(pngs), 9):
        sheet = Image.new("RGB", (W * 3, W * 3), "white")
        for i, p in enumerate(pngs[k:k + 9]):
            im = Image.open(p).convert("RGB")
            im.thumbnail((W, W))
            sheet.paste(im, ((i % 3) * W, (i // 3) * W))
            ImageDraw.Draw(sheet).text(((i % 3) * W + 4, (i // 3) * W + 4), p.name[:3], fill="red")
        sheet.save(f"{prefix}_{k // 9}.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("csv")
    ap.add_argument("out")
    ap.add_argument("kind", choices=["ltap", "cut_out"])
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8")))
    if a.limit:
        rows = rows[:a.limit]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pngs = []
    for i, r in enumerate(rows):
        p = out / f"{i:03d}_{r['scenario_id'][:8]}.png"
        draw(Path(a.root), r, a.kind, p)
        pngs.append(p)
    sheets(pngs, str(out.parent / f"_sheet_{a.kind}"))
    print(f"{len(rows)} png -> {out}")


if __name__ == "__main__":
    main()
