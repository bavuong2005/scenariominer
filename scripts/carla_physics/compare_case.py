"""Kiểm tra vật lý quỹ đạo CARLA của một ca và so với esmini (cùng scenario).

usage (trong carla-worker hoặc api): python compare_case.py <case_dir> [--json out.json]

Đọc <case_dir>/control_log.csv (run_case.sh), reference.json và case.json (prepare_case.py). In ra:
- `check_carla` (R14a): luật vật lý trên quỹ đạo CARLA, COLLISION_SENSOR, TRACKING_ERROR (tốc độ lệch esmini);
- mỗi actor: RMS/max lệch tốc độ, tick giảm tốc < -10 m/s² (dấu hiệu bó phanh), giảm tốc lớn nhất;
- chỉ trên đường thẳng: lệch quãng đi so với esmini và lệch vị trí cùng thời điểm, khoảng cách tới đường
  esmini (cho người đi bộ). Trên Town05 tọa độ khác bản gốc nên bỏ phần vị trí.
CARLA dùng hệ tay trái: trên đường thẳng x giống OpenSCENARIO, y đổi dấu.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scenariominer.pipeline_core.physics_check import carla_csv_to_trajectory, check_carla

SPIKE_DECEL = -10.0   # m/s², từ vị trí: dấu hiệu bó phanh / lỗi engine (R40)


def compare_role(c: dict, e: dict, straight: bool) -> dict:
    tc = np.asarray(c["t"])
    keep = tc <= max(e["t"])
    tc = tc[keep]
    sp = np.asarray(c["speed"])[keep]
    ev = np.interp(tc, e["t"], e["speed"])
    x, y = np.asarray(c["x"])[keep], np.asarray(c["y"])[keep]
    pos_v = np.r_[sp[0], np.hypot(np.diff(x), np.diff(y)) / np.maximum(np.diff(tc), 1e-6)]
    acc = np.diff(pos_v) / np.maximum(np.diff(tc), 1e-6)
    out = dict(speed_rms=float(np.sqrt(np.mean((sp - ev) ** 2))), speed_max_abs=float(np.abs(sp - ev).max()),
               decel_spikes=int((acc < SPIKE_DECEL).sum()), max_decel_pos=float(-acc.min()) if acc.size else 0.0)
    if straight:
        ex, ey = np.interp(tc, e["t"], e["x"]), np.interp(tc, e["t"], e["y"])
        y = -y
        err = np.hypot(x - ex, y - ey)
        ref_path = np.c_[e["x"], e["y"]]
        off = np.array([np.min(np.hypot(*(ref_path - p).T)) for p in np.c_[x, y]])
        dist_c = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
        dist_e = np.r_[0, np.cumsum(np.hypot(np.diff(ex), np.diff(ey)))]
        out.update(pos_rms=float(np.sqrt(np.mean(err ** 2))), pos_max=float(err.max()),
                   path_off_rms=float(np.sqrt(np.mean(off ** 2))), path_off_max=float(off.max()),
                   distance_gap_end=float(dist_c[-1] - dist_e[-1]))
    return {k: round(v, 3) if isinstance(v, float) else v for k, v in out.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case_dir", type=Path)
    ap.add_argument("--json", type=Path, help="ghi kết quả ra file JSON")
    args = ap.parse_args()
    d = args.case_dir
    ref = json.loads((d / "reference.json").read_text(encoding="utf-8"))
    case = json.loads((d / "case.json").read_text(encoding="utf-8"))
    tr = carla_csv_to_trajectory(d / "control_log.csv")
    result = check_carla(tr, ref)
    straight = case["map"] == "straight"
    result["compare"] = {role: compare_role(tr["entities"][role], ref["entities"][role], straight)
                         for role in ("Ego", "Actor") if role in tr["entities"] and role in ref.get("entities", {})}
    result["case"] = case

    print(f"== {d.name} ({case['map']}, {case['kind']}): {result['status']}")
    for v in result["violations"]:
        print(f"   {v['code']:20s} {v['actor']:9s} value {v['value']} limit {v['limit']} {v['unit'] or ''}"
              f" t {v['t']} n {v['count']} {v.get('other', '')}")
    for role, m in result["compare"].items():
        print(f"   {role:5s} " + " | ".join(f"{k} {v}" for k, v in m.items()))
    for role, m in result["metrics"].items():
        keys = ("max_decel", "max_accel", "max_jerk", "max_brake_cmd", "init_velocity_set")
        print(f"   {role:5s} metrics " + ", ".join(f"{k} {m[k]}" for k in keys if k in m))
    if args.json:
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
