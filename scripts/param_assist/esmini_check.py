"""Đối chiếu mô hình nhanh R46 với esmini trên event AV2 thật (chạy trong container api).

    PYTHONPATH=<thư mục chứa scenariominer> python esmini_check.py <AV2 val dir> <out.jsonl> \
        [--per-type 30] [--samples 5] [--seed 7] [--max-scenes 3000]

Mỗi event: bộ giá trị đo + `--samples` bộ ngẫu nhiên đều trong Min/Max đề xuất (0,8/1,2). Bộ bị
`CONCRETE_INVALID` thì bỏ (không sinh được). Mỗi bộ: mô hình nhanh và esmini, ghi một dòng JSONL;
cuối cùng in bảng tóm tắt (cũng ghi `<out>.summary.json`).
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scenariominer.param_assist import derived as d
from scenariominer.param_assist.tools import eligibility_errors
from scenariominer.pipeline_core.detect import process_scenario
from scenariominer.pipeline_core.logical import extract_logical, plausibility
from scenariominer.pipeline_core.simulate import find_esmini, min_ttc, run_esmini, ttc_level
from scenariominer.pipeline_core.xosc_gen import ROAD_FILE_NAME, build_xosc, write_road

LEVELS = ("va_cham", "nghiem_trong", "nhe", "khong")


def run_one(q: dict, esmini: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        write_road(tmp)
        path = tmp / "s.xosc"
        build_xosc(q, road_file=ROAD_FILE_NAME).write_xml(str(path))
        r = run_esmini(path, float(q["duration"]), esmini)
    if r["sim"] is None or not r["sim_ok"]:
        return dict(sim_ok=False, error=r["errors"][:200])
    dist, ttc, coll = min_ttc(r["sim"], q["event_type"] == "pedestrian_crossing")
    return dict(sim_ok=True, min_ttc=round(ttc, 4) if math.isfinite(ttc) else None, collision=coll,
                level=ttc_level(ttc, coll), closest=round(dist, 4))


def summarise(rows: list[dict]) -> dict:
    out = {}
    by_type = defaultdict(list)
    for row in rows:
        if row["esmini"]["sim_ok"]:
            by_type[row["event_type"]].append(row)
    for event_type, items in sorted(by_type.items()):
        agree = sum(r["model"]["predicted_conflict"] == r["esmini"]["level"] for r in items)
        coll = sum(r["model"]["collision"] == r["esmini"]["collision"] for r in items)
        confusion = Counter((r["model"]["predicted_conflict"], r["esmini"]["level"]) for r in items)
        errs = [abs(r["model"]["min_ttc"] - r["esmini"]["min_ttc"]) for r in items
                if r["model"]["min_ttc"] is not None and r["esmini"]["min_ttc"] is not None
                and min(r["model"]["min_ttc"], r["esmini"]["min_ttc"]) <= 10]
        both_none = sum(r["model"]["min_ttc"] is None and r["esmini"]["min_ttc"] is None for r in items)
        one_none = sum((r["model"]["min_ttc"] is None) != (r["esmini"]["min_ttc"] is None) for r in items)
        out[event_type] = dict(
            runs=len(items), events=len({r["event"] for r in items}),
            synthetic_ego_runs=sum(r["ego_synthetic"] for r in items),
            conflict_agreement=round(agree / len(items), 3),
            collision_agreement=round(coll / len(items), 3),
            min_ttc_abs_err_median=round(float(np.median(errs)), 3) if errs else None,
            min_ttc_abs_err_p90=round(float(np.percentile(errs, 90)), 3) if errs else None,
            min_ttc_pairs=len(errs), min_ttc_both_none=both_none, min_ttc_one_none=one_none,
            confusion={f"{m}->{e}": n for (m, e), n in sorted(confusion.items())},
        )
    out["esmini_failed"] = sum(not r["esmini"]["sim_ok"] for r in rows)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("av2_dir", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--per-type", type=int, default=30)
    ap.add_argument("--samples", type=int, default=5)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--max-scenes", type=int, default=3000)
    args = ap.parse_args(argv)
    esmini = find_esmini(None) or find_esmini(__import__("os").environ.get("ESMINI_BIN"))
    if esmini is None:
        print("Không tìm thấy esmini (ESMINI_BIN).", file=sys.stderr)
        return 2
    rng = random.Random(args.seed)
    scenes = sorted(p for p in args.av2_dir.iterdir() if p.is_dir())
    rng.shuffle(scenes)
    need = {t: args.per_type for t in d.EVENT_TYPES}
    rows, started = [], time.time()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as fh:
        for n_scene, sdir in enumerate(scenes[:args.max_scenes]):
            wanted = [t for t, k in need.items() if k > 0]
            if not wanted:
                break
            try:
                scene = process_scenario(sdir, event_types=wanted)
            except Exception as exc:  # noqa: BLE001 - scene hỏng thì bỏ
                print(f"bỏ scene {sdir.name}: {type(exc).__name__}", file=sys.stderr)
                continue
            for i, ev in enumerate(scene.events):
                if need.get(ev["event_type"], 0) <= 0:
                    continue
                ev["event_id"] = f"{scene.scene_id}-{i}"
                try:
                    logical = extract_logical(ev, scene.trk)
                except Exception:  # noqa: BLE001
                    continue
                if plausibility(logical) or eligibility_errors(logical):
                    continue
                need[ev["event_type"]] -= 1
                ranges = d.ranges_from_parameters(d.default_parameters(logical), logical)
                candidates = [{}] + [{k: rng.uniform(lo, hi) for k, (lo, hi) in ranges.items()}
                                     for _ in range(args.samples)]
                for values in candidates:
                    model = d.evaluate(logical, values, ranges)
                    if "CONCRETE_INVALID" in model["rejections"]:
                        continue
                    q = d.apply_values(logical, values)
                    sim = run_one(q, esmini)
                    row = dict(event=ev["event_id"], event_type=ev["event_type"],
                               ego_synthetic=bool(logical.get("ego_synthetic")),
                               observed=not values, values=model["values"],
                               model={k: v for k, v in model.items() if k not in ("values", "model_version")},
                               esmini=sim)
                    rows.append(row)
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            if n_scene % 50 == 0:
                print(f"[{time.time() - started:6.0f}s] scene {n_scene}, còn cần {need}, {len(rows)} lần chạy",
                      file=sys.stderr, flush=True)
    summary = summarise(rows)
    summary["needed_left"] = need
    summary["elapsed_s"] = round(time.time() - started, 1)
    args.out.with_suffix(".summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                                     encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
