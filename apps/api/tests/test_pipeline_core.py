"""pipeline_core phải khớp code gốc (golden T0) và tôn trọng hợp đồng tham số (data_model.md)."""
import json
import math
from pathlib import Path

import pytest
from scenariominer.pipeline_core.detect import SceneReadError, process_scenario
from scenariominer.pipeline_core.generate import ESMINI_MISSING, generate_and_simulate
from scenariominer.pipeline_core.logical import extract_logical
from scenariominer.pipeline_core.parameters import build_parameters, missing_for_xosc

REQUIRED_KEYS = {
    "cut_in": {"start_time", "lane_change_duration", "initial_gap", "ego_speed", "actor_speed", "min_distance"},
    "hard_braking": {"start_time", "speed_before", "speed_after", "deceleration", "brake_duration",
                     "ego_speed", "initial_gap"},   # R45
    "pedestrian_crossing": {"start_time", "ego_speed", "pedestrian_speed", "initial_distance",
                            "crossing_duration", "min_distance", "time_to_closest"},
}
EGO_KEYS = {"ego_speed", "initial_distance", "min_distance", "time_to_closest", "initial_gap"}


def _close(a, b):
    if isinstance(a, float) or isinstance(b, float):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    return a == b


LEGACY_LOGICAL = Path(__file__).resolve().parent / "fixtures" / "legacy_logical_3840ea5e.json"


@pytest.fixture(scope="module")
def scene(scene_dir, golden):
    """Event của scene 3840ea5e: cut-in do detector hiện tại tìm, cộng hard braking của bản 2.0.0 lấy từ golden.
    Từ 4.0.0 (R54) detector không còn trả phanh gấp này (xe sau có THW > 3 s), nhưng Run cũ vẫn giữ nó. Golden ghi
    ego của nó là AV, nên gán `other_id = "AV"` để trích như event 4.0.0 (không còn ego minh họa, R26a)."""
    sr = process_scenario(scene_dir)
    braking = [dict(e["detector"], other_id=e["logical"]["ego_id"]) for e in golden["events"]
               if e["detector"]["event_type"] == "hard_braking"]
    sr.events = [e for e in sr.events if e["event_type"] == "cut_in"] + braking
    for i, e in enumerate(sr.events):
        e["event_id"] = f"{sr.scene_id}-{i}"
        e["scenario_id"] = sr.scene_id
    return sr


@pytest.fixture(scope="module")
def logicals(scene):
    """Cùng thứ tự golden (cut-in, phanh gấp, 2 người đi bộ). Hai ca người đi bộ là `logical.json` của Run cũ có ego
    minh họa (đã lưu trước khi bỏ nhánh này): generator, tham số và esmini vẫn phải dựng được dữ liệu cũ."""
    legacy = json.loads(LEGACY_LOGICAL.read_text(encoding="utf-8"))
    return [extract_logical(e, scene.trk) for e in scene.events] + legacy


def _non_cut_in(events, key=None):
    """Golden là mốc của code gốc (2.0.0). Từ 3.0.0 cut-in đổi (R43), nên chỉ so hard braking và pedestrian."""
    return [e for e in events if (e[key] if key else e)["event_type"] != "cut_in"]


def test_v4_drops_golden_events_without_affected_vehicle(scene_dir):
    """R54: phanh gấp và người đi bộ của 2.0.0 trên scene này không có xe bị ảnh hưởng => 4.0.0 không trả."""
    assert [e["event_type"] for e in process_scenario(scene_dir).events] == ["cut_in"]


def test_logical_matches_golden(logicals, golden):
    exp_events = _non_cut_in(golden["events"], "detector")
    assert len(_non_cut_in(logicals)) == len(exp_events)
    for got, exp in zip(_non_cut_in(logicals), exp_events):
        for key, value in exp["logical"].items():
            assert _close(got[key], value), (got["event_type"], key, got[key], value)


def test_extract_logical_never_builds_synthetic_ego(scene):
    """R26a (4.0.0): thiếu `other_id` thì báo lỗi, không đặt ego minh họa."""
    ev = dict(next(e for e in scene.events if e["event_type"] == "hard_braking"))
    for missing in (None, float("nan")):
        with pytest.raises(ValueError, match="other_id"):
            extract_logical({**ev, "other_id": missing}, scene.trk)
    ev.pop("other_id")
    with pytest.raises(ValueError, match="other_id"):
        extract_logical(ev, scene.trk)


def test_event_type_filter_skips_other_detectors(conflict_scene_dir):
    sr = process_scenario(conflict_scene_dir, event_types=["hard_braking"])
    assert [e["event_type"] for e in sr.events] == ["hard_braking"]


def test_v4_events_have_affected_vehicle_as_ego(conflict_scene_dir):
    """Scene 0a85bcf8: xe 6096 phanh gấp vì người đi bộ 6586 băng qua trước đầu; xe 5204 chạy sau xe 6096."""
    sr = process_scenario(conflict_scene_dir)
    by = {e["event_type"]: e for e in sr.events}
    assert sorted(by) == ["hard_braking", "pedestrian_crossing"]
    hb, ped = by["hard_braking"], by["pedestrian_crossing"]
    assert (hb["actor_id"], hb["other_id"]) == ("6096", "5204")
    assert min(hb["follower_min_ttc"] or 99, hb["follower_min_thw"]) <= 3.0
    assert (ped["actor_id"], ped["other_id"]) == ("6586", "6096")
    assert ped["min_ttc"] <= 3.0 and ped["crossing_angle"] > 45
    for e in (hb, ped):
        e["event_id"] = f"{sr.scene_id}-{e['event_type']}"
        lg = extract_logical(e, sr.trk)
        assert lg["ego_id"] == e["other_id"] and lg["ego_synthetic"] is False


def test_fixture_cut_in_v3(scene):
    cuts = [e for e in scene.events if e["event_type"] == "cut_in"]
    assert len(cuts) == 1
    c = cuts[0]
    assert (c["actor_id"], c["other_id"], c["side"]) == ("83816", "AV", "right")
    assert c["follower_is_ego"] is True and c["near_edge"] is True
    assert 0 <= c["t_start"] <= 8 and 25 <= c["t_end"] <= 38


def test_missing_fields_are_not_filled_with_zero(scene, logicals):
    # AV2 MF không có ax/ay: pipeline không được tự thêm cột/khóa gia tốc bằng 0.
    assert not {"ax", "ay"} & set(scene.trk.columns)
    for p in logicals:
        params = build_parameters(p)
        keys = {x["key"] for x in params}
        assert keys <= REQUIRED_KEYS[p["event_type"]]
        assert not {"ax", "ay"} & keys
        if p["ego_synthetic"]:
            assert not keys & EGO_KEYS, "ego minh họa không được ghi như số đo (R26a)"
        else:
            assert keys == REQUIRED_KEYS[p["event_type"]]
        for x in params:
            assert x["range_source"] == "suggested"
            assert x["value_source"] in {"observed", "computed"}
            assert x["range_min"] <= x["range_max"]


def test_synthetic_pedestrian_ego_omits_ego_parameters(logicals):
    """Scenario cũ có ego minh họa (R26a) vẫn không ghi tham số ego như số đo."""
    peds = [p for p in logicals if p["event_type"] == "pedestrian_crossing"]
    assert peds and all(p["ego_synthetic"] for p in peds)
    keys = {x["key"] for x in build_parameters(peds[0])}
    assert keys == {"start_time", "pedestrian_speed", "crossing_duration"}


def test_defaulted_lane_change_duration_is_not_reported(logicals):
    p = dict(next(q for q in logicals if q["event_type"] == "cut_in"), lc_duration_defaulted=True,
             lc_duration=3.0)
    params = build_parameters(p)
    keys = {x["key"] for x in params}
    assert "lane_change_duration" not in keys and "start_time" not in keys
    assert missing_for_xosc("cut_in", params) == ["lane_change_duration", "start_time"]


def test_generate_without_esmini_keeps_statuses_separate(logicals):
    g = generate_and_simulate(logicals[0], esmini=None)
    assert g.xosc.startswith("<?xml") and "OpenSCENARIO" in g.xosc
    assert "straight_road.xodr" in g.xosc and "OpenDRIVE" in g.xodr
    assert g.simulation.xml_status == "valid"
    assert g.simulation.sim_status == "unknown"       # XML hợp lệ ≠ mô phỏng đạt (R14)
    assert g.simulation.failure_reason == ESMINI_MISSING


def _ped_logicals(logicals):
    peds = [p for p in logicals if p["event_type"] == "pedestrian_crossing"]
    assert peds, "fixture phải có ca người đi bộ"
    return peds


def test_pedestrian_walks_from_t0_like_log(logicals):
    """R41: tốc độ Init = actor_v0, đường băng qua chạy từ t = 0, tốc độ theo actor_profile (tuyến tính)."""
    import xml.etree.ElementTree as ET

    from scenariominer.pipeline_core.xosc_gen import ped_path_length
    for p in _ped_logicals(logicals):
        root = ET.fromstring(generate_and_simulate(p, esmini=None).xosc)
        init = root.find("./Storyboard/Init/Actions/Private[@entityRef='Actor']")
        assert float(init.find(".//AbsoluteTargetSpeed").get("value")) == pytest.approx(p["actor_v0"])
        walk = root.find(".//Event[@name='walk']")
        assert walk.find(".//FollowTrajectoryAction") is not None and walk.find(".//SpeedAction") is None
        assert float(walk.find(".//SimulationTimeCondition").get("value")) == 0.0
        verts = [(float(v.get("x")), float(v.get("y"))) for v in walk.findall(".//Vertex/Position/WorldPosition")]
        steps = [math.dist(a, b) for a, b in zip(verts[:-1], verts[1:])]
        assert verts[0] == pytest.approx((100.0 + p["gap0"], -1.75 + p["lat0"]))
        assert min(steps) > 0 and sum(steps) >= ped_path_length(p["actor_profile"]) - 1e-6
        # R42: đường đi theo các điểm log của actor_path (góc gấp bo tròn nên lệch đỉnh tối đa nửa đoạn).
        segs = list(zip(verts[:-1], verts[1:]))
        for _, x, y in p["actor_path"]:
            assert min(_seg_dist((100.0 + x, -1.75 + y), a, b) for a, b in segs) < 1.0
        assert _max_turn_deg(verts) <= 10.0 + 1e-6
        prof = p["actor_profile"]
        speeds = [root.find(f".//Event[@name='ped_v{k}']") for k in range(len(prof) - 1)]
        assert all(e is not None for e in speeds)
        for e, (ta, _), (tb, vb) in zip(speeds, prof[:-1], prof[1:]):
            dyn = e.find(".//SpeedActionDynamics")
            assert dyn.get("dynamicsShape") == "linear" and float(dyn.get("value")) == pytest.approx(max(tb - ta, 0.1))
            assert float(e.find(".//AbsoluteTargetSpeed").get("value")) == pytest.approx(vb)
            assert float(e.find(".//SimulationTimeCondition").get("value")) == pytest.approx(ta + 0.01)


def test_ped_polyline_follows_log_path():
    from scenariominer.pipeline_core.xosc_gen import ped_polyline
    q = dict(gap0=20.0, lat0=-3.0, ped_dir=1.0, actor_profile=[[0.0, 1.5], [4.0, 1.5]],
             actor_path=[[0.0, 20.0, -3.0], [1.0, 21.0, -2.0], [1.5, 21.3, -1.7], [2.0, 22.0, -1.0]])
    pts = ped_polyline(q)
    # Điểm 1,5 s cách điểm trước < 1 m nên bị bỏ; đoạn cuối kéo dài theo hướng chéo 45°.
    assert [c for x, y, _ in pts[:3] for c in (x, y)] == pytest.approx([120.0, -4.75, 121.0, -3.75, 122.0, -2.75])
    assert all(h == pytest.approx(math.pi / 4) for _, _, h in pts)
    length = sum(math.dist(a[:2], b[:2]) for a, b in zip(pts[:-1], pts[1:]))
    assert length == pytest.approx(25.0)                     # đủ ped_path_length (6 m đi + 5 m < 25 m)
    # Không có actor_path (bản ghi cũ) hoặc người gần như đứng yên: đường vuông góc như R41.
    for path in (None, [[0.0, 20.0, -3.0], [1.0, 20.3, -2.8]]):
        old = ped_polyline({**q, "actor_path": path})
        assert len(old) == 2 and old[1][:2] == pytest.approx((120.0, -4.75 + 25.0))
        assert old[0][2] == pytest.approx(math.pi / 2)


def _max_turn_deg(pts):
    hd = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in zip(pts[:-1], pts[1:])]
    return max((abs(math.degrees((h2 - h1 + math.pi) % (2 * math.pi) - math.pi)) for h1, h2 in zip(hd[:-1], hd[1:])),
               default=0.0)


def test_ped_polyline_rounds_sharp_corners():
    from scenariominer.pipeline_core.xosc_gen import ped_polyline
    q = dict(gap0=20.0, lat0=-3.0, ped_dir=1.0, actor_profile=[[0.0, 1.5], [4.0, 1.5]],
             actor_path=[[0.0, 20.0, -3.0], [1.0, 22.0, -3.0], [2.0, 22.0, -1.0], [3.0, 20.5, -1.0]])
    pts = [(x, y) for x, y, _ in ped_polyline(q)]
    corners = [(122.0, -4.75), (122.0, -2.75)]               # hai góc vuông của log
    assert all(min(math.dist(c, pt) for pt in pts) > 0.2 for c in corners)
    # Góc đầu: đoạn tiếp tuyến 1 m (nửa đoạn 2 m), bán kính 1 m => giữa cung cách đỉnh √2 − 1.
    mid = min(pts, key=lambda pt: math.dist(pt, corners[0]))
    assert math.dist(mid, corners[0]) == pytest.approx(math.sqrt(2) - 1, abs=0.02)
    assert pts[0] == pytest.approx((120.0, -4.75)) and _max_turn_deg(pts) <= 10.0 + 1e-6
    assert all(math.dist(a, b) > 1e-6 for a, b in zip(pts[:-1], pts[1:]))
    # Quay đầu gần 180°: vẫn bo, không có đoạn dài 0.
    q["actor_path"] = [[0.0, 20.0, -3.0], [1.0, 21.5, -3.0], [2.0, 20.1, -2.9]]
    pts = [(x, y) for x, y, _ in ped_polyline(q)]
    assert _max_turn_deg(pts) <= 10.0 + 1e-6 and min(math.dist(a, b) for a, b in zip(pts[:-1], pts[1:])) > 1e-6


def test_ped_path_length_covers_profile():
    from scenariominer.pipeline_core.xosc_gen import ped_path_length
    assert ped_path_length([[0.0, 1.0], [5.0, 1.0]]) == 25.0               # 5 m đi + 5 m dư < 25 m
    assert ped_path_length([[0.0, 3.0], [10.0, 3.0]]) == pytest.approx(35.0)  # 30 m đi + 5 m dư
    assert ped_path_length([[0.0, 3.0], [10.0, 3.0]], scale=0.5) == 25.0


def _seg_dist(p, a, b):
    ab, ap = (b[0] - a[0], b[1] - a[1]), (p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, (ap[0] * ab[0] + ap[1] * ab[1]) / max(ab[0] ** 2 + ab[1] ** 2, 1e-12)))
    return math.dist(p, (a[0] + t * ab[0], a[1] + t * ab[1]))


def test_esmini_pedestrian_crosses_from_t0_without_speed_jump(logicals, esmini_path):
    from scenariominer.pipeline_core.xosc_gen import ped_polyline
    if esmini_path is None:
        pytest.skip("esmini không có trên máy này (đặt ESMINI_BIN)")
    for p in _ped_logicals(logicals):
        sim = generate_and_simulate(p, esmini_path).simulation
        actor = sim.trajectory["entities"]["Actor"]
        assert actor["speed"][0] == pytest.approx(p["actor_v0"], abs=0.05)
        # Đi theo đường log (R42) từ t = 0, không đi dọc làn: mọi điểm nằm trên polyline.
        path = [pt[:2] for pt in ped_polyline(p)]
        for x, y in zip(actor["x"], actor["y"]):
            assert min(_seg_dist((x, y), a, b) for a, b in zip(path[:-1], path[1:])) < 0.1
        assert abs(actor["y"][-1] - actor["y"][0]) > 0.5
        assert ("SPEED_JUMP", "Actor") not in {(v["code"], v["actor"]) for v in sim.physics["violations"]}


def test_generate_with_esmini_matches_golden(logicals, golden, esmini_path):
    if esmini_path is None:
        pytest.skip("esmini không có trên máy này (đặt ESMINI_BIN)")
    for p, exp in zip(logicals, golden["events"]):
        g = generate_and_simulate(p, esmini_path)
        # Người đi bộ đổi theo R41/R42 (generator 2.2.0); xe giữ mốc gốc.
        ref = exp.get("sim_esmini_3_11_generator_2_2", exp["sim_windows_esmini_3_11"])
        assert g.simulation.xml_status == "valid"
        assert g.simulation.sim_status == "passed", g.simulation.failure_reason
        # Golden đo bằng esmini Windows; bản Linux cùng phiên bản cho phép lệch nhỏ.
        assert g.simulation.rmse_longitudinal == pytest.approx(ref["rmse_lon"], abs=0.05)
        assert g.simulation.rmse_lateral == pytest.approx(ref["rmse_lat"], abs=0.05)


def _sim(ego, actor):
    """Bảng mô phỏng kiểu dat2csv: (time, x, y, h, speed) cho Ego và Actor."""
    import pandas as pd
    rows = [dict(time=t, name=n, x=x, y=y, h=0.0, speed=v)
            for n, track in (("Ego", ego), ("Actor", actor)) for t, x, y, v in track]
    return pd.DataFrame(rows)


def test_min_ttc_and_level_follow_notebook():
    from scenariominer.pipeline_core.simulate import min_ttc, ttc_level
    # Ego 10 m/s đuổi actor đứng yên, cùng làn: khoảng hở hộp bao = dx − 4,5.
    sim = _sim([(0.0, 0.0, 0.0, 10.0), (1.0, 10.0, 0.0, 10.0)],
               [(0.0, 30.0, 0.0, 0.0), (1.0, 30.0, 0.0, 0.0)])
    dist, ttc, collision = min_ttc(sim)
    assert dist == pytest.approx(20.0) and ttc == pytest.approx((20.0 - 4.5) / 10.0) and not collision
    assert ttc_level(ttc, collision) == "nhe"                   # 1,55 s: trong (1,5; 3] s
    assert ttc_level(1.5, False) == "nghiem_trong" and ttc_level(2.0, False) == "nhe"
    assert ttc_level(5.0, False) == "khong" and ttc_level(9.0, True) == "va_cham"
    # Chồng hộp bao => va chạm; người đi bộ dùng hộp 0,6 m.
    hit = _sim([(0.0, 0.0, 0.0, 5.0)], [(0.0, 2.0, 0.5, 0.0)])
    assert min_ttc(hit)[2] is True
    assert min_ttc(_sim([(0.0, 0.0, 0.0, 5.0)], [(0.0, 0.0, 1.3, 0.0)]), actor_is_ped=True)[2] is False


def test_sim_to_trajectory_shapes_entities():
    from scenariominer.pipeline_core.simulate import sim_to_trajectory
    sim = _sim([(0.05, 1.0, -1.75, 10.0), (0.0, 0.0, -1.75, 10.0)],
               [(0.0, 30.0, -5.25, 8.0), (0.05, 30.4, -5.2, 8.0)])
    tr = sim_to_trajectory(sim, "car")
    assert tr["actor_kind"] == "car" and tr["dt"] == 0.05 and tr["duration"] == 0.05
    assert tr["entities"]["Ego"]["t"] == [0.0, 0.05]          # đã sắp theo thời gian
    assert tr["entities"]["Ego"]["x"] == [0.0, 1.0]
    assert set(tr["entities"]["Actor"]) == {"t", "x", "y", "h", "speed"}
    json.dumps(tr, allow_nan=False)


def test_sim_to_trajectory_drops_non_finite_rows():
    """dat2csv có ô NaN/inf: bỏ mẫu đó, không để json.dumps(allow_nan=False) làm hỏng cả Run."""
    from scenariominer.pipeline_core.simulate import sim_to_trajectory
    sim = _sim([(0.0, 0.0, -1.75, 10.0), (0.05, float("nan"), -1.75, 10.0), (0.1, 1.0, -1.75, 10.0)],
               [(0.0, 30.0, -5.25, float("inf")), (0.05, 30.4, -5.2, 8.0), (0.1, 30.8, -5.2, 8.0)])
    tr = sim_to_trajectory(sim, "car")
    assert tr["entities"]["Ego"]["t"] == [0.0, 0.1] and tr["entities"]["Actor"]["t"] == [0.05, 0.1]
    json.dumps(tr, allow_nan=False)


def test_generate_with_esmini_keeps_trajectory(logicals, esmini_path):
    if esmini_path is None:
        pytest.skip("esmini không có trên máy này (đặt ESMINI_BIN)")
    for p in logicals:
        tr = generate_and_simulate(p, esmini_path).simulation.trajectory
        assert tr is not None and {"Ego", "Actor"} <= set(tr["entities"])
        # Ngoài Ego/Actor chỉ có xe nền thật từ log (R43 xe nền, Bg1..Bg5).
        assert all(k.startswith("Bg") for k in set(tr["entities"]) - {"Ego", "Actor"})
        assert tr["duration"] == pytest.approx(p["duration"], abs=0.2)
        assert tr["actor_kind"] == ("pedestrian" if p["event_type"] == "pedestrian_crossing" else "car")


def test_generate_without_esmini_has_no_trajectory(logicals):
    assert generate_and_simulate(logicals[0], esmini=None).simulation.trajectory is None


def test_broken_scene_reports_reason_without_path(tmp_path):
    sid = "00000000-0000-0000-0000-000000000000"
    d = tmp_path / sid
    d.mkdir()
    (d / f"scenario_{sid}.parquet").write_bytes(b"not parquet")
    (d / f"log_map_archive_{sid}.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SceneReadError) as err:
        process_scenario(d)
    assert err.value.reason.startswith("read_error")
    assert str(tmp_path) not in err.value.reason
