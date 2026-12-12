"""Ca từ trang review người đi bộ 4.3.0 (2026-12-09): detector 4.4.0 (R62) và hướng xe c2 lúc xe đứng / bò.

Fixture `fixtures/av2_review_v44/val/`:
- 0c7bbc91: hàng xe chờ, xe `137550` nhích tới vạch qua đường rồi đứng, cả nhóm người băng qua trước đầu xe
  (cách 7–9 m); 4.3.0 bỏ vì xe không chạy >= 2 m/s lúc người ở trước đầu;
- 0c5927ae: xe `18122` 9 → 5 m/s, người `18314` băng qua dải thân xe lúc đầu xe còn cách 17–23 m rồi ra khỏi trước
  khi xe tới; 4.3.0 bỏ (hở > 15 m, lúc xe tới người đã ra khỏi hành lang);
- 0a8f17d6: xe rẽ trái, người đi trên vỉa hè bên phải; 4.3.0 và 4.4.0 đều bỏ (đúng);
- 0b89d708: event người `99291` trước xe `98996`; esmini quay Bg3 (đứng yên) 90° trong 2 s đầu và Ego 50° lúc gần
  dừng vì lệnh bám độ lệch ngang log (nhiễu vị trí) chạy khi xe không có tốc độ dọc.
"""
from pathlib import Path

import numpy as np
import pytest
from scenariominer.pipeline_core.detect import DETECTOR_CFG, process_scenario
from scenariominer.pipeline_core.logical import GENERATOR_CFG, extract_logical
from scenariominer.pipeline_core.road_geometry import build_c2_scenario
from scenariominer.pipeline_core.road_geometry.method_c import LAT_V_HOLD, _lat_knots

ROOT = Path(__file__).resolve().parent / "fixtures" / "av2_review_v44" / "val"


def _sid(prefix):
    return next(p.name for p in ROOT.iterdir() if p.name.startswith(prefix))


def _peds(prefix):
    return process_scenario(ROOT / _sid(prefix), event_types=["pedestrian_crossing"])


def test_queue_stopped_at_crossing_detected():
    ev = [e for e in _peds("0c7bbc91").events if e["other_id"] == "137550"]
    # 6 người 4.2.0 bắt (0c7bbc91-bo0..bo5) đều có lại; xe đứng lúc người qua nên không phải event nào cũng có TTC
    assert {"137081", "137330", "137387", "137453", "137465", "137605"} <= {e["actor_id"] for e in ev}
    assert all(e["pass_frames"] >= DETECTOR_CFG["PED_CONFLICT_MIN_FRAMES"] for e in ev)
    assert all(e["pass_gap_min"] <= DETECTOR_CFG["PED_PASS_GAP_MIN"] for e in ev)


def test_pedestrian_clearing_ahead_of_braking_car_detected():
    ev = [e for e in _peds("0c5927ae").events if e["actor_id"] == "18314"]
    assert len(ev) == 1 and ev[0]["other_id"] == "18122"
    assert DETECTOR_CFG["PED_PASS_GAP_MIN"] < ev[0]["pass_gap_min"] <= DETECTOR_CFG["PED_PASS_GAP_MAX"]


def test_left_turn_with_pedestrian_on_right_sidewalk_still_ignored():
    assert _peds("0a8f17d6").events == []


def test_lateral_knots_split_where_offset_hold_starts():
    """Xe chậm dần tới dừng: đoạn lệnh ngang không được vắt qua lúc bắt đầu giữ độ lệch (v < LAT_V_HOLD)."""
    t = np.round(np.arange(0, 4.01, 0.1), 2)
    v = np.maximum(3.0 - t, 0.05)
    k_hold = int(np.argmax(v < LAT_V_HOLD))
    off = np.where(np.arange(len(t)) < k_hold, -0.3 + 0.1 * t / t[k_hold], -0.2)
    states = [(o, o, 0) for o in off]
    assert k_hold in _lat_knots(t, states, v)
    assert k_hold not in _lat_knots(t, states)                       # không có tốc độ: một đoạn thẳng như trước


def test_c2_vehicles_do_not_spin_when_slow(tmp_path, esmini_path):
    if esmini_path is None:
        pytest.skip("esmini không có trên máy này (đặt ESMINI_BIN)")
    from scenariominer.pipeline_core.generate import simulate_file

    sid = _sid("0b89d708")
    result = process_scenario(ROOT / sid, event_types=["pedestrian_crossing"])
    ev = next(e for e in result.events if (e["actor_id"], e["other_id"]) == ("99291", "98996"))
    j = result.events.index(ev)
    lg = extract_logical(dict(ev, event_id=f"{sid}-{j}", scenario_id=sid), result.trk, GENERATOR_CFG)
    build_c2_scenario(lg, result.trk, result.mp, tmp_path)
    sim = simulate_file(tmp_path / "scenario.xosc", lg, esmini_path)
    assert sim.sim_status == "passed", sim.failure_reason
    ents = sim.trajectory["entities"]
    cars = [n for n in ents if n == "Ego" or (n.startswith("Bg") and not n.startswith("BgPed"))]
    assert "Bg3" in cars
    for n in cars:
        h = np.unwrap(np.asarray(ents[n]["h"], float))
        # trước: Bg3 đứng yên quay 79° -> 349°, Ego 79° -> 129° lúc gần dừng
        assert np.degrees(h.max() - h.min()) <= 25.0, n
