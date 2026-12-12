"""Bản c2 (R55) trên các scene cut-out từng bị bỏ hoặc dựng sai (trang review detector 4.1.0, 2026-12-07).

Fixture `fixtures/av2_c2_regress/val/` (thư mục riêng, không đổi số scene của test khác):
- 00f87aa6: làn AV2 một chiều rộng ~11 m (xe đỗ bên phải) bị kẹp bề rộng; làn tách đôi ở ranh road nối vào làn mọc từ
  bề rộng ~0 nên Actor giật ngang;
- 1d3a6b39: road nhập bị nâng thành connecting road ngay trước làn giao lộ (connecting road nối connecting road);
- 1b15ffc1: làn giao lộ ở mép vùng bản đồ mất junction, 5 road thường cùng nối vào một road nhiều làn;
- 1d1000aa: làn kết thúc so le 6,5 m trước cuối road rồi vào giao lộ, connecting road sau nó không có connection;
- 1c930b87: cut-out tách làn đo được 1,0 s, khoảng ±20 % nằm dưới cận dưới vật lý của mẫu đổi làn đường thẳng.

Từ detector 4.2.0 (R60) cut-out của 1b15ffc1 bị loại (Obstacle lệch hướng chạy của ego 5,8 m); test bản đồ vẫn dựng
event đó bằng cấu hình bỏ điều kiện này (`MAP_CFG`).
"""
from pathlib import Path

import numpy as np
import pytest
from scenariominer.pipeline import RealPipeline
from scenariominer.pipeline_core.detect import DETECTOR_CFG, process_scenario
from scenariominer.pipeline_core.logical import GENERATOR_CFG, extract_logical
from scenariominer.pipeline_core.parameters import build_parameters
from scenariominer.pipeline_core.road_geometry import entity_tracks
from scenariominer.pipeline_core.road_geometry.method_c import STAGGER_FWD_M, Network
from scenariominer.pipeline_core.validators import validate_concrete, validate_ranges

ROOT = Path(__file__).resolve().parent / "fixtures" / "av2_c2_regress"
SCENES = sorted(p.name for p in (ROOT / "val").iterdir())
WIDE = "00f87aa6-facd-4a4c-97d0-a54fb8034d01"
FAST_LC = "1c930b87-2dff-4486-b4f6-edc16871b0e4"
OFF_HEADING = "1b15ffc1-1484-463f-99fe-ac2aaba52cb8"      # R60: Obstacle không nằm trên hướng chạy của ego
MAP_CFG = dict(DETECTOR_CFG, CO_O_HEAD_MARGIN=1e9)


def _cut_out(scene_id):
    result = process_scenario(ROOT / "val" / scene_id, MAP_CFG, event_types=["cut_out"])
    events = [e for e in result.events if e["event_type"] == "cut_out"]
    assert events, scene_id
    ev = dict(events[0], event_id=f"{scene_id}-0", scenario_id=scene_id)
    return extract_logical(ev, result.trk, GENERATOR_CFG), result


def _network(scene_id):
    lg, result = _cut_out(scene_id)
    return Network(result.mp, entity_tracks(lg, result.trk, repair=True), extend=True), result


@pytest.mark.parametrize("scene_id", SCENES)
def test_c2_links_routable(scene_id):
    """Ba dạng liên kết esmini 3.11 không đi route qua được ("Invalid waypoint ... can't find direction").

    Ngoài phạm vi (giới hạn đã biết, không có route nào trong các ca này đi qua): làn rẽ ra giữa road (so le quá
    `STAGGER_FWD_M`), và road nhập giữ là road thường vì ngay sau nó là giao lộ (chỉ ghi được một road trước)."""
    net, _ = _network(scene_id)
    by = net.by_id
    for r in net.roads:
        for side in ("pred", "succ"):
            link = getattr(r, side)
            if r.junction > 0 and link and link[0] == "road":
                assert by[link[1]].junction < 0, f"connecting road {r.id} nối connecting road {link[1]}"
        lanes = {k for sec in r.sections for k in sec.lanes}
        if r.span and all(net.lanes[k]["inter"] for k in lanes) and (not r.pred or not by[r.pred[1]].span):
            # làn giao lộ bắt đầu ở mép vùng bản đồ (chỉ có road cuống phía trước) vẫn là connecting road
            assert r.junction > 0, f"road {r.id} dựng từ làn giao lộ {sorted(lanes)} mất junction"
        if r.junction < 0 and r.succ and r.succ[0] == "road":
            t = by[r.succ[1]]
            merge_before_junction = any(u.junction > 0 for u in net._adjacent(t, "succ").values())
            if t.junction < 0 and not merge_before_junction:
                assert t.pred and t.pred[:2] == ("road", r.id), f"road {r.id} → {t.id} nhưng {t.id} ghi trước là {t.pred}"
        if r.junction > 0 and r.pred and r.pred[0] == "road" and by[r.pred[1]].junction < 0:
            q = by[r.pred[1]]
            ends = [q.ref.length - q.span[k][1] for k in net._pred(r.sections[0].lanes[0]) if k in q.span]
            if ends and min(ends) > STAGGER_FWD_M:
                continue
            conns = net.connections.get(r.junction, [])
            assert any(inc == q.id and con == r.id and links for inc, con, _, links in conns),                 f"connecting road {r.id} không có connection từ road {q.id}"


def test_c2_keeps_wide_av2_lane_and_links_split_to_nearest_lane():
    net, result = _network(WIDE)
    wide = "415028229"                       # làn một chiều ~11 m, xe đỗ bên phải
    r = net.lane_road[wide]
    sec = r.sections[-1]
    e = sec.edges(r.ref.length)
    i = sec.lanes.index(wide)
    assert e[i] - e[i + 1] > 9.0
    # tách đôi ở cuối: 415029909 (trái) mọc từ bề rộng ~0, 415029745 (phải) là phần tiếp nối của làn rộng
    t = net.by_id[r.succ[1]]
    assert t.sections[0].lanes[-r.lane_succ[sec.lane_id(wide)] - 1] == "415029745"


def test_fast_cut_out_range_is_feasible_and_c2_skips_straight_template_check():
    lg, _ = _cut_out(FAST_LC)
    assert lg["lc_duration"] < 1.5
    params = build_parameters(lg, GENERATOR_CFG)
    lc = next(p for p in params if p["key"] == "lane_change_duration")
    assert (lc["range_min"], lc["range_max"]) == (1.5, 1.8)
    validate_ranges(params)                                   # trước đây: "miền không có thời lượng đổi làn khả thi"
    validate_concrete(lg, straight_template=False)
    with pytest.raises(ValueError, match="lc_duration"):     # biến thể đường thẳng vẫn chặn giá trị đo được
        validate_concrete(lg)


def test_c2_esmini_keeps_all_cut_out_events(esmini_path):
    if esmini_path is None:
        pytest.skip("esmini không có trên máy này (đặt ESMINI_BIN)")
    p = RealPipeline(av2_root=ROOT)
    p.esmini = esmini_path
    result = p.run(run_id="r-c2", dataset="av2_val", dataset_path=None, max_scenes=len(SCENES),
                   event_types=["cut_out"], progress=lambda *_: None)
    assert not result.geometry_rejected, result.geometry_rejected
    scenes = {e.logical["scenario_id"] for e in result.events}
    assert scenes == set(SCENES) - {OFF_HEADING}
    for e in result.events:
        assert e.xosc is not None, e.simulation and e.simulation.failure_reason
        assert e.logical["road_geometry"] == "av2_c2"
        assert e.simulation.sim_status == "passed", e.simulation.failure_reason
    wide = next(e for e in result.events if e.logical["scenario_id"].startswith(WIDE[:8]))
    actor = wide.simulation.trajectory["entities"]["Actor"]
    step = np.hypot(np.diff(actor["x"]), np.diff(actor["y"]))
    assert step.max() < 1.0                                   # không còn bước nhảy ngang ở ranh road


def test_cut_out_obstacle_must_be_on_ego_heading():
    """R60: Obstacle chỉ nằm trên quỹ đạo về sau của ego (lệch hướng chạy lúc đó 5,8 m ở 66 m) không tính."""
    def events(scene_id, cfg=DETECTOR_CFG):
        return process_scenario(ROOT / "val" / scene_id, cfg, event_types=["cut_out"]).events

    assert events(OFF_HEADING) == []
    assert events(OFF_HEADING, MAP_CFG)
    for scene_id in sorted(set(SCENES) - {OFF_HEADING}):
        kept = events(scene_id)
        assert kept, scene_id
        assert all(abs(e["obstacle_lat"]) <= 1.9 + 0.5 for e in kept)


def test_range_below_policy_moves_to_policy_min_and_keeps_observed():
    """Xe chen bắt đầu ngang/sau ego: `initial_gap` âm (log 0c766f6d-1: −0,72 m). Policy biến thể cut-in ≥ 5 m."""
    lg, _ = _cut_out(FAST_LC)
    lg = dict(lg, event_type="cut_in", gap0=-0.72)
    gap = next(p for p in build_parameters(lg, GENERATOR_CFG) if p["key"] == "initial_gap")
    assert gap["observed"] == -0.72 and (gap["range_min"], gap["range_max"]) == (5.0, 6.0)
    validate_ranges(build_parameters(lg, GENERATOR_CFG))


def test_c2_skips_straight_template_window_and_pedestrian_cap():
    lg, _ = _cut_out(FAST_LC)
    late = dict(lg, lc_start=lg["duration"] - 0.2)      # ego đi đường cong: mốc đổi làn đo trong khung cố định rơi cuối cửa sổ
    validate_concrete(late, straight_template=False)
    with pytest.raises(ValueError, match="cửa sổ không phủ"):
        validate_concrete(dict(late, lc_duration=2.0))
    runner = {"event_type": "pedestrian_crossing", "duration": 3.1, "t_event": 0.6, "event_dur": 0.6,
              "ego_v0": 8.6, "actor_v0": 0.03, "ped_v": 3.36}   # log 00a3a9a7-0: người chạy
    validate_concrete(runner, straight_template=False)
    with pytest.raises(ValueError, match="pedestrian_speed"):
        validate_concrete(runner)
