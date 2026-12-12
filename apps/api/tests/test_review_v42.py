"""Ca lỗi từ trang review detector 4.1.0 (2026-12-07): kịch bản gốc c2 (R55) và detector 4.2.0 (R60).

Fixture `fixtures/av2_review_v42/val/`:
- 0c216391 (cut-in): nhãn làn log là làn mới mọc hẹp hoặc xe còn sát mép làn khi đổi số làn; esmini gán lại làn cũ
  theo vị trí, mọi lệnh bám độ lệch sau đó lệch một bề rộng làn (Ego trôi 3,3 m); lệnh dịch ngang kích theo quãng
  đường cắt lệnh đổi số làn giữa chừng;
- 0c6b1cf2 (cut-in): làn trái giữa road là làn giao lộ (lối rẽ ngang qua), road mất làn giữa chừng, Actor và Bg1 đi
  thẳng ở làn đó bị esmini đẩy sang làn phải 3 m;
- 0a7981e1 (phanh gấp): Actor rẽ trái băng qua làn ngược chiều lên vỉa hè, esmini giữ xe chạy dọc road;
- 00a22f29, 00a3a9a7 (người đi bộ): người chỉ đi trên vỉa hè (00a3a9a7 đi song song mép đường) vẫn bị bắt (R60).
"""
import re
from pathlib import Path

import numpy as np
import pytest
from scenariominer.pipeline_core.detect import DETECTOR_CFG, process_scenario
from scenariominer.pipeline_core.logical import GENERATOR_CFG, extract_logical
from scenariominer.pipeline_core.road_geometry import build_c2_scenario, entity_tracks
from scenariominer.pipeline_core.road_geometry.method_c import LAT_TOL_M, Network, _lat_knots, offroad_start

ROOT = Path(__file__).resolve().parent / "fixtures" / "av2_review_v42" / "val"


def _scene(prefix):
    return next(p.name for p in ROOT.iterdir() if p.name.startswith(prefix))


def _event(prefix, event_type, actor_id):
    sid = _scene(prefix)
    result = process_scenario(ROOT / sid, event_types=[event_type])
    ev = next(e for e in result.events if str(e["actor_id"]) == actor_id)
    j = result.events.index(ev)
    return extract_logical(dict(ev, event_id=f"{sid}-{j}", scenario_id=sid), result.trk, GENERATOR_CFG), result


@pytest.mark.parametrize("prefix,ped", [("00a22f29", "95699"), ("00a3a9a7", "48098")])
def test_pedestrian_only_on_sidewalk_not_detected(prefix, ped):
    sid = _scene(prefix)

    def actors(cfg):
        return {str(e["actor_id"]) for e in process_scenario(ROOT / sid, cfg, event_types=["pedestrian_crossing"]).events}

    assert ped not in actors(DETECTOR_CFG)                               # R60: không lên lòng đường
    # 4.1.0 bắt (hệ thân xe tức thời); từ 4.3.0 (R61) người không bước vào đường xe đi nên bỏ cả khi tắt R60
    assert ped not in actors(dict(DETECTOR_CFG, PED_ROAD_MIN_FRAMES=0))


def test_straight_junction_lane_joins_the_road_it_crosses():
    lg, result = _event("0c6b1cf2", "cut_in", "174247")
    net = Network(result.mp, entity_tracks(lg, result.trk, repair=True), extend=True)
    # 244844379 → 244844250 (làn giao lộ đi thẳng) → 244844418, bên phải 244844455 → 244844595 → 244844429 là làn thường
    assert result.mp["lanes"]["244844250"]["inter"]
    road = net.lane_road["244844379"]
    assert net.lane_road["244844250"] is road and net.lane_road["244844418"] is road
    assert all(len(sec.lanes) >= 2 for sec in road.sections)


def test_vehicle_leaving_same_direction_lanes_follows_timed_log(tmp_path):
    lg, result = _event("0a7981e1", "hard_braking", "105749")
    tracks = entity_tracks(lg, result.trk, repair=True)
    i = offroad_start(tracks["Actor"], result.mp)
    assert i is not None and 1.0 < tracks["Actor"]["t"][i] < 2.0
    assert offroad_start(tracks["Ego"], result.mp) is None
    build_c2_scenario(lg, result.trk, result.mp, tmp_path)
    xosc = (tmp_path / "scenario.xosc").read_text(encoding="utf-8")
    assert 'name="Actor_timed"' in xosc
    t_cut = tracks["Actor"]["t"][i]
    # không còn lệnh tốc độ/ngang của Actor sau mốc chuyển (cắt FollowTrajectoryAction)
    speed_times = [float(v) for v in re.findall(r'name="t_Actor_v\d+"[^>]*>\s*<ByValueCondition>\s*<SimulationTimeCondition value="([\d.]+)"', xosc)]
    assert speed_times and max(speed_times) < t_cut


def test_lateral_knots_follow_offset_shape():
    t = np.round(np.arange(0, 5.01, 0.1), 2)
    ramp = [(0.5 * x, 0.5 * x, 0) for x in t[:21]]                    # dịch ngang đều trong 2 s: một đoạn
    assert _lat_knots(t[:21], ramp) == [0, 20]
    bend = [(min(x, 2.0), min(x, 2.0), 0) for x in t]                  # dừng dịch ở 2 s: thêm mốc ở góc
    k = _lat_knots(t, bend)
    assert 20 in k and len(k) <= 4
    sw = [(0.0, 0.0, 1 if i == 30 else 0) for i in range(len(t))]      # đổi số làn luôn là mốc
    assert 30 in _lat_knots(t, sw)
    long = [(0.0, 0.0, 0)] * len(t)
    assert max(np.diff([t[i] for i in _lat_knots(t, long)])) <= 2.0
    wave = [(0.3 * np.sin(x * 2), 0.3 * np.sin(x * 2), 0) for x in t]
    kw = _lat_knots(t, wave)
    for a, b in zip(kw[:-1], kw[1:]):
        for i in range(a, b + 1):
            lin = wave[a][1] + (wave[b][0] - wave[a][1]) * (t[i] - t[a]) / (t[b] - t[a])
            assert abs(wave[i][0] - lin) <= LAT_TOL_M + 1e-9


def test_lateral_shift_waits_for_lane_label_switch(tmp_path):
    lg, result = _event("0c216391", "cut_in", "70880")
    build_c2_scenario(lg, result.trk, result.mp, tmp_path)
    xosc = (tmp_path / "scenario.xosc").read_text(encoding="utf-8")
    lcs = re.findall(r'<Event name="(\w+)_lc(\d+)"', xosc)
    assert lcs
    for who, n in lcs:
        ev = re.search(rf'<Event name="{who}_lat{n}".*?</Event>', xosc, re.S)
        if ev:          # lệnh dịch ngang ngay sau lệnh đổi số làn: kích khi lệnh đó xong
            assert f'storyboardElementRef="{who}_lc{n}"' in ev.group(0)
    assert 'shape="sinusoidal"' not in re.sub(r'<Event name="\w+_v\d+".*?</Event>', "", xosc, flags=re.S)


def _max_dev(sim, tracks, name, tail=0.5):
    e, lg = sim.trajectory["entities"][name], tracks[name]
    t = np.asarray(e["t"])
    ok = (t >= lg["t"][0]) & (t <= lg["t"][-1] - tail)
    lx, ly = np.interp(t[ok], lg["t"], lg["x"]), np.interp(t[ok], lg["t"], lg["y"])
    return float(np.hypot(np.asarray(e["x"])[ok] - lx, np.asarray(e["y"])[ok] - ly).max())


@pytest.mark.parametrize("prefix,event_type,actor,limit", [
    ("0c216391", "cut_in", "70880", 0.6),        # trước: Ego 3,2 m, Actor 2,8 m
    ("0c6b1cf2", "cut_in", "174247", 0.8),       # trước: Actor 3,1 m (Ego lệch dọc ~0,6 m từ đầu: tốc độ đầu track)
    ("0a7981e1", "hard_braking", "105749", 0.6),  # trước: Actor 4,6 m
])
def test_c2_esmini_follows_log(tmp_path, esmini_path, prefix, event_type, actor, limit):
    if esmini_path is None:
        pytest.skip("esmini không có trên máy này (đặt ESMINI_BIN)")
    from scenariominer.pipeline_core.generate import simulate_file

    lg, result = _event(prefix, event_type, actor)
    tracks = build_c2_scenario(lg, result.trk, result.mp, tmp_path)
    sim = simulate_file(tmp_path / "scenario.xosc", lg, esmini_path)
    assert sim.sim_status == "passed", sim.failure_reason
    for name in ("Ego", "Actor"):
        assert _max_dev(sim, tracks, name) <= limit, name
