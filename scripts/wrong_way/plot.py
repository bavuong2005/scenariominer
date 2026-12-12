"""Vẽ ứng viên xe ngược chiều: làn (mũi tên hướng làn), quỹ đạo xe, đoạn ngược chiều, xe bị ảnh hưởng.

python plot.py <AV2 val dir> <candidates.csv> <out_dir> [--limit N]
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

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps" / "api"))
from scenariominer.pipeline_core import detect as D  # noqa: E402


def draw(root: Path, row: dict, out: Path):
    df, m = D.load_scenario(root / row["scenario_id"])
    origin = D.get_origin(df)
    trk = D.preprocess_tracks(df, origin)
    trk["track_id"] = trk.track_id.astype(str)
    mp = D.build_map(m, origin)
    g = trk[trk.track_id == row["track_id"]].sort_values("timestep")
    f0, f1 = int(row["f0"]), int(row["f1"])
    seg = g[(g.timestep >= f0) & (g.timestep <= f1)]
    cx, cy = seg.x.mean(), seg.y.mean()
    R = 45
    fig, ax = plt.subplots(figsize=(8, 8))
    for ln in mp["lanes"].values():
        cl = ln["cl"]
        if np.all(np.hypot(cl[:, 0] - cx, cl[:, 1] - cy) > R + 20):
            continue
        poly = np.vstack([ln["L"], ln["R"][::-1]])
        ax.fill(poly[:, 0], poly[:, 1], color="#f3d9a4" if ln["inter"] else "#dddddd", alpha=0.6, lw=0.3, ec="#999")
        k = len(cl) // 2
        if len(cl) >= 2:
            k = min(max(k, 0), len(cl) - 2)
            d = cl[k + 1] - cl[k]
            d = d / max(np.hypot(*d), 1e-6) * 2.5
            ax.arrow(cl[k, 0], cl[k, 1], d[0], d[1], head_width=1.0, color="#555", lw=0.5)
    others = trk[(trk.timestep == (f0 + f1) // 2) & trk.object_type.isin(D.DETECTOR_CFG["VEH_TYPES"])]
    ax.scatter(others.x, others.y, s=12, c="#888", zorder=3)
    ax.plot(g.x, g.y, color="#1f77b4", lw=1, zorder=4)
    ax.plot(seg.x, seg.y, color="#d62728", lw=3, zorder=5, label=f"ngược chiều {row['dur_s']} s")
    ax.scatter([g.x.iloc[0]], [g.y.iloc[0]], c="#1f77b4", marker="o", s=30, zorder=6)
    if row.get("other_id"):
        o = trk[trk.track_id == row["other_id"]].sort_values("timestep")
        ax.plot(o.x, o.y, color="#2ca02c", lw=1.5, zorder=4, label=f"xe kia {row['other_id']} TTC {row['min_ttc']} s")
    ax.set_xlim(cx - R, cx + R)
    ax.set_ylim(cy - R, cy + R)
    ax.set_aspect("equal")
    ax.legend(loc="upper right", fontsize=8)
    ax.set_title(f"{row['scenario_id'][:8]} track {row['track_id']} cat {row['category']} "
                 f"f{f0}-{f1} v {row['v_mean']} m/s", fontsize=9)
    fig.savefig(out, dpi=90, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("csv")
    ap.add_argument("out")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8")))
    if a.limit:
        rows = rows[:a.limit]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for i, r in enumerate(rows):
        draw(Path(a.root), r, out / f"{i:03d}_{r['scenario_id'][:8]}_{r['track_id']}.png")
    print(f"{len(rows)} png -> {out}")


if __name__ == "__main__":
    main()
