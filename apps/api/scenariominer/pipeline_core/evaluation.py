"""Ghép dự đoán với nhãn tay theo R23/R23a và tính precision theo mẫu kèm CI95 Wilson.

Chạy:  python -m scenariominer.pipeline_core.evaluation <labels.csv> <reviewed_predictions.csv> [--overlap 0.5]
"""
import argparse
import csv
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

DEFAULT_OVERLAP = 0.5


@dataclass(frozen=True)
class Interval:
    scene_id: str
    event_type: str
    track_ids: frozenset
    start_time: float
    end_time: float
    ref: str = ""


def temporal_iou(a: Interval, b: Interval) -> float:
    inter = max(0.0, min(a.end_time, b.end_time) - max(a.start_time, b.start_time))
    union = max(a.end_time, b.end_time) - min(a.start_time, b.start_time)
    if union <= 0:   # cả hai là điểm thời gian
        return 1.0 if a.start_time == b.start_time else 0.0
    return inter / union


def match(labels: list[Interval], predictions: list[Interval], overlap: float) -> dict[str, str | None]:
    """Ghép tham lam theo IoU giảm dần; mỗi nhãn ghép tối đa một dự đoán. Trả {pred.ref: label.ref | None}."""
    pairs = []
    for i, p in enumerate(predictions):
        for j, lab in enumerate(labels):
            if (p.scene_id, p.event_type) != (lab.scene_id, lab.event_type) or not (p.track_ids & lab.track_ids):
                continue
            iou = temporal_iou(p, lab)
            if iou >= overlap:
                pairs.append((iou, i, j))
    used_p, used_l, out = set(), set(), {p.ref: None for p in predictions}
    for _, i, j in sorted(pairs, key=lambda x: -x[0]):
        if i in used_p or j in used_l:
            continue
        used_p.add(i)
        used_l.add(j)
        out[predictions[i].ref] = labels[j].ref
    return out


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def _read(path: Path, ref_col: str) -> list[Interval]:
    with open(path, encoding="utf-8", newline="") as f:
        return [Interval(r["scene_id"], r["event_type"], frozenset(r["track_ids"].split(";")),
                         float(r["start_time"]), float(r["end_time"]), r[ref_col]) for r in csv.DictReader(f)]


def precision_by_type(labels: list[Interval], predictions: list[Interval], overlap: float) -> list[dict]:
    matched = match(labels, predictions, overlap)
    by_type = defaultdict(lambda: [0, 0])
    for p in predictions:
        by_type[p.event_type][1] += 1
        by_type[p.event_type][0] += matched[p.ref] is not None
    rows = []
    for t in sorted(by_type):
        tp, n = by_type[t]
        lo, hi = wilson(tp, n)
        rows.append(dict(event_type=t, n_reviewed=n, tp=tp, fp=n - tp, precision=round(tp / n, 3),
                         ci95_low=round(lo, 2), ci95_high=round(hi, 2), overlap=overlap))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("labels", type=Path)
    ap.add_argument("predictions", type=Path)
    ap.add_argument("--overlap", type=float, default=DEFAULT_OVERLAP)
    args = ap.parse_args(argv)
    rows = precision_by_type(_read(args.labels, "id"), _read(args.predictions, "event_id"), args.overlap)
    w = csv.DictWriter(__import__("sys").stdout, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)


if __name__ == "__main__":
    main()
