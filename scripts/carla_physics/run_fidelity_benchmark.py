"""Offline 3-tier fidelity benchmark: Log <-> esmini <-> CARLA (R45).

Usage (inside api/worker container or local env with PYTHONPATH=apps/api):
  python scripts/carla_physics/run_fidelity_benchmark.py --out-md report/benchmark_fidelity.md
  python scripts/carla_physics/run_fidelity_benchmark.py --manifest report/benchmark_manifest.json --labels report/labels/carla_tracking_benchmark_labels.csv --sweep-thresholds
"""

import argparse
import csv
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scenariominer.pipeline_core.physics_check import (
    PHYSICS_LIMITS,
    carla_csv_to_trajectory,
    check_carla,
    check_trajectory,
    tracking_errors,
)
from scenariominer.pipeline_core.simulate import (
    conflict_match,
    trajectory_fidelity,
    trajectory_safety_metrics,
    ttc_error,
)

DEFAULT_STORAGE = Path(os.getenv("SCENARIOMINER_STORAGE_ROOT", "/var/lib/scenariominer/artifacts")) / "scenarios"


def _latest_carla_csv(scenario_dir: Path) -> Path | None:
    candidates: list[Path] = []
    review_dir = scenario_dir / "review"
    if review_dir.is_dir():
        candidates.extend(review_dir.glob("*/control_log.csv"))
    direct = scenario_dir / "carla_review" / "control_log.csv"
    if direct.is_file():
        candidates.append(direct)
    if not candidates:
        return None
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def _r14a_v3_cell(r14a_status: str, v3_has_error: bool | None) -> str | None:
    if v3_has_error is None:
        return None
    r_ok = r14a_status == "passed"
    v_ok = not v3_has_error
    if r_ok and v_ok:
        return "R14a_Pass__V3_Pass"
    if r_ok and not v_ok:
        return "R14a_Pass__V3_Fail"
    if not r_ok and not v_ok:
        return "R14a_Fail__V3_Fail"
    return "R14a_Fail__V3_Pass"


def evaluate_scenario(scenario_dir: Path, limits: dict | None = None) -> dict | None:
    logical_path = scenario_dir / "logical.json"
    traj_path = scenario_dir / "trajectory.json"
    if not logical_path.is_file() or not traj_path.is_file():
        return None
    logical = json.loads(logical_path.read_text(encoding="utf-8"))
    traj = json.loads(traj_path.read_text(encoding="utf-8"))
    fid = trajectory_fidelity(logical, traj)
    r14a = check_trajectory(traj, limits)

    carla_csv = _latest_carla_csv(scenario_dir)
    carla_block = None
    v3_has_error = None
    if carla_csv is not None:
        ctraj = carla_csv_to_trajectory(carla_csv)
        cphysics = check_carla(ctraj, reference=traj, limits=limits)
        csafe = trajectory_safety_metrics(ctraj)
        esafe = trajectory_safety_metrics(traj)
        tracks = [v for v in cphysics["violations"] if v["code"] == "TRACKING_ERROR"]
        v3_has_error = bool(tracks)
        carla_block = {
            "csv": str(carla_csv),
            "physics_status": cphysics["status"],
            "tracking_status": "warning" if v3_has_error else "passed",
            "tracking_violations": tracks,
            "min_dist_carla": csafe["min_dist"],
            "min_dist_error_carla": (
                round(abs(csafe["min_dist"] - esafe["min_dist"]), 4)
                if csafe["min_dist"] is not None and esafe["min_dist"] is not None else None
            ),
            "min_ttc_error_carla": ttc_error(csafe["min_ttc"], esafe["min_ttc"]),
            "conflict_carla": csafe["conflict_level"],
            "conflict_match_carla": conflict_match(csafe["conflict_level"], esafe["conflict_level"]),
        }

    return {
        "scenario_id": scenario_dir.name,
        "scene_id": logical.get("scenario_id"),
        "event_type": logical.get("event_type"),
        "curved": bool(logical.get("curved")),
        "ego_synthetic": bool(logical.get("ego_synthetic")),
        "group": "group1_straight_real_ego" if (not logical.get("curved") and not logical.get("ego_synthetic")) else "group2_curved_or_proxy",
        "log_vs_esmini": fid,
        "r14a_status": r14a["status"],
        "r14a_codes": sorted({f"{v['code']}:{v['actor']}" for v in r14a["violations"]}),
        "carla": carla_block,
        "matrix_cell": _r14a_v3_cell(r14a["status"], v3_has_error),
    }


def _percentiles(values: list[float]) -> str:
    clean = [v for v in values if v is not None and np.isfinite(v)]
    if not clean:
        return "—"
    p25, p50, p75, p90 = np.percentile(clean, [25, 50, 75, 90])
    return f"P25={p25:.2f} / P50={p50:.2f} / P75={p75:.2f} / P90={p90:.2f} (n={len(clean)})"


def _sweep_thresholds(rows: list[dict], labels_by_id: dict[str, dict], storage: Path) -> list[str]:
    lines = ["## Sensitivity Analysis (V3 Calibration)", ""]
    labeled = [r for r in rows if r["scenario_id"] in labels_by_id and r.get("carla")]
    if not labeled:
        lines.append("_Chưa có nhãn tay khớp với các ca có `control_log.csv`._")
        return lines

    def eval_grid(subset: list[dict], title: str, grid: list[tuple[float, float]], is_ped: bool):
        lines.append(f"### {title} (n={len(subset)})")
        lines.append("")
        lines.append("| Speed err (m/s) | Duration (s) | TP | FP | FN | TN | Precision | Recall | F1 |")
        lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for spd, dur in grid:
            tp = fp = fn = tn = 0
            limits = dict(PHYSICS_LIMITS)
            if is_ped:
                limits["carla_tracking_ped_speed_error"] = spd
            else:
                limits["carla_tracking_speed_error"] = spd
            limits["carla_tracking_duration_s"] = dur
            for r in subset:
                sdir = storage / r["scenario_id"]
                traj = json.loads((sdir / "trajectory.json").read_text(encoding="utf-8"))
                ctraj = carla_csv_to_trajectory(Path(r["carla"]["csv"]))
                pred_mismatch = bool(tracking_errors(ctraj, traj, limits))
                truth_mismatch = labels_by_id[r["scenario_id"]]["label"] == "mismatch"
                if pred_mismatch and truth_mismatch:
                    tp += 1
                elif pred_mismatch and not truth_mismatch:
                    fp += 1
                elif not pred_mismatch and truth_mismatch:
                    fn += 1
                else:
                    tn += 1
            prec = tp / (tp + fp) if (tp + fp) else 0.0
            rec = tp / (tp + fn) if (tp + fn) else 0.0
            f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
            lines.append(f"| {spd:.1f} | {dur:.1f} | {tp} | {fp} | {fn} | {tn} | {prec:.3f} | {rec:.3f} | {f1:.3f} |")
        lines.append("")

    veh_rows = [r for r in labeled if r["event_type"] != "pedestrian_crossing"]
    ped_rows = [r for r in labeled if r["event_type"] == "pedestrian_crossing"]
    veh_grid = [(s, d) for s in (1.0, 1.5, 2.0) for d in (0.3, 0.5)]
    ped_grid = [(s, d) for s in (0.3, 0.5) for d in (0.3, 0.5)]
    if veh_rows:
        eval_grid(veh_rows, "Ô tô (cut_in + hard_braking)", veh_grid, is_ped=False)
    if ped_rows:
        eval_grid(ped_rows, "Người đi bộ (pedestrian_crossing)", ped_grid, is_ped=True)
    return lines


def render_markdown(rows: list[dict], sweep_lines: list[str] | None = None) -> str:
    lines = ["# Báo cáo Benchmark Độ khớp 3 tầng (Log ↔ esmini ↔ CARLA)", ""]
    lines.append(f"Tổng số kịch bản đánh giá: **{len(rows)}** · Policy: `{PHYSICS_LIMITS['version']}`")
    lines.append("")

    for group_key, title in (
        ("group1_straight_real_ego", "Nhóm 1 — Đường thẳng, Ego thật (`curved=False, ego_synthetic=False`)"),
        ("group2_curved_or_proxy", "Nhóm 2 — Đường cong hoặc Ego minh họa"),
    ):
        subset = [r for r in rows if r["group"] == group_key]
        lines.append(f"## {title} (n={len(subset)})")
        lines.append("")
        if not subset:
            lines.append("_Không có kịch bản nào trong nhóm này._")
            lines.append("")
            continue
        for metric in ("ade", "rmse_lat", "speed_rmse_actor", "min_dist_error_abs"):
            vals = [r["log_vs_esmini"].get(metric) for r in subset]
            lines.append(f"- **{metric}**: {_percentiles(vals)}")
        exact = sum(1 for r in subset if r["log_vs_esmini"]["conflict_match"]["exact"])
        within1 = sum(1 for r in subset if r["log_vs_esmini"]["conflict_match"]["within_one"])
        lines.append(f"- **conflict_match**: khớp chính xác `{exact}/{len(subset)}`, lệch ≤ 1 bậc `{within1}/{len(subset)}`")
        lines.append("")

    lines.append("## Kiểm tra vật lý R14a (esmini)")
    lines.append("")
    by_type = defaultdict(list)
    for r in rows:
        by_type[r["event_type"]].append(r)
    for etype, rs in sorted(by_type.items()):
        st = Counter(r["r14a_status"] for r in rs)
        lines.append(f"- `{etype}` (n={len(rs)}): {dict(st)}")
    lines.append("")

    carla_rows = [r for r in rows if r.get("carla")]
    lines.append(f"## Ma trận phân rã R14a × V3 trên CARLA (n={len(carla_rows)})")
    lines.append("")
    if carla_rows:
        cells = Counter(r["matrix_cell"] for r in carla_rows)
        for cell, n in sorted(cells.items()):
            lines.append(f"- `{cell}`: **{n}**")
        lines.append(f"- `min_dist_error_carla`: {_percentiles([r['carla']['min_dist_error_carla'] for r in carla_rows])}")
    else:
        lines.append("_Chưa có ca nào có `control_log.csv` của CARLA trong storage._")
    lines.append("")

    if sweep_lines:
        lines.extend(sweep_lines)
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--storage", type=Path, default=DEFAULT_STORAGE)
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--labels", type=Path)
    ap.add_argument("--sweep-thresholds", action="store_true")
    ap.add_argument("--out-jsonl", type=Path)
    ap.add_argument("--out-md", type=Path)
    args = ap.parse_args()

    if args.manifest and args.manifest.is_file():
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        dirs = [args.storage / item["scenario_id"] for item in manifest.get("scenarios", [])]
    else:
        dirs = [p.parent for p in sorted(args.storage.glob("*/logical.json"))]

    rows = [row for d in dirs if (row := evaluate_scenario(d)) is not None]
    labels_by_id: dict[str, dict] = {}
    if args.labels and args.labels.is_file():
        with args.labels.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                labels_by_id[r["scenario_id"]] = r

    sweep_lines = _sweep_thresholds(rows, labels_by_id, args.storage) if args.sweep_thresholds else None
    md = render_markdown(rows, sweep_lines)
    print(md)
    if args.out_jsonl:
        args.out_jsonl.parent.mkdir(parents=True, exist_ok=True)
        args.out_jsonl.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(md, encoding="utf-8")


if __name__ == "__main__":
    main()
