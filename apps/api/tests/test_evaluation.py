"""Ghép nhãn theo R23/R23a: số precision trong report/precision_v2.md phải tái lập được từ file nhãn."""
from pathlib import Path

from scenariominer.pipeline_core.evaluation import Interval, _read, match, precision_by_type, temporal_iou, wilson

LABELS = Path(__file__).resolve().parents[3] / "report" / "labels"


def iv(ref, s, e, tracks=("1",), scene="s", typ="cut_in"):
    return Interval(scene, typ, frozenset(tracks), s, e, ref)


def test_temporal_iou():
    assert temporal_iou(iv("a", 0, 2), iv("b", 1, 3)) == 1 / 3
    assert temporal_iou(iv("a", 0, 1), iv("b", 2, 3)) == 0


def test_match_requires_type_scene_actor_and_overlap():
    labels = [iv("L1", 0, 2)]
    preds = [iv("P1", 0, 2, tracks=("9",)), iv("P2", 0, 2, typ="hard_braking"), iv("P3", 0.1, 2), iv("P4", 0, 2)]
    out = match(labels, preds, 0.5)
    assert out["P1"] is None and out["P2"] is None
    assert sum(v == "L1" for v in out.values()) == 1          # một nhãn ghép tối đa một dự đoán
    assert out["P4"] == "L1"                                   # IoU cao nhất thắng


def test_wilson_matches_reported_interval():
    lo, hi = wilson(28, 40)
    assert (round(lo, 2), round(hi, 2)) == (0.55, 0.82)


def test_precision_v2_reproducible():
    rows = precision_by_type(_read(LABELS / "av2_val_labels_v2.csv", "id"),
                             _read(LABELS / "av2_val_reviewed_predictions_v2.csv", "event_id"), 0.5)
    got = {r["event_type"]: (r["n_reviewed"], r["tp"], r["precision"]) for r in rows}
    assert got == {"cut_in": (40, 28, 0.7), "hard_braking": (40, 40, 1.0), "pedestrian_crossing": (40, 39, 0.975)}
