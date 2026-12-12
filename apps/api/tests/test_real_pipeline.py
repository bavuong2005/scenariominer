"""RealPipeline (T5) và worker (T6): đúng hợp đồng PipelineResult, đi hết queued → running → succeeded."""
import json
import shutil
from pathlib import Path

import pytest
from scenariominer.pipeline import PipelineError, RealPipeline

AV2_ROOT = Path(__file__).resolve().parent / "fixtures" / "av2"
SCENE_ID = "3840ea5e-d050-4f75-ad39-bd328a9026f4"          # cut-in
CONFLICT_SCENE_ID = "0a85bcf8-47a8-4e02-9c16-205bd1454b8c"  # phanh gấp + người đi bộ (4.0.0)


def make_pipeline(esmini=None):
    p = RealPipeline(av2_root=AV2_ROOT)
    p.esmini = esmini
    return p


def run(pipeline, **kw):
    steps = []
    args = dict(run_id="r1", dataset="av2_val", dataset_path=None, max_scenes=5,
                event_types=["cut_in", "hard_braking", "pedestrian_crossing"],
                progress=lambda step, value: steps.append((step, value)))
    args.update(kw)
    return pipeline.run(**args), steps


def test_run_returns_contract_without_esmini():
    result, steps = run(make_pipeline())
    assert result.scene_count == 2 and not result.scene_errors
    assert [(e.scene_id, e.event_type) for e in result.events] == [
        (CONFLICT_SCENE_ID, "hard_braking"), (CONFLICT_SCENE_ID, "pedestrian_crossing"), (SCENE_ID, "cut_in")]
    assert [s for s, _ in steps][0] == "normalize" and steps[-1][0] == "generate_and_sim"
    assert {"normalize", "detect", "parameters", "generate_and_sim"} <= {s for s, _ in steps}
    assert [v for _, v in steps] == sorted(v for _, v in steps)
    assert result.processing_seconds is not None
    for e in result.events:
        assert e.confidence is None                 # detector luật không có độ tin cậy
        assert e.detector_name == "av2-rule-detector" and e.detector_version == "4.4.0"
        assert e.detector_config["BRAKE_THR"] == -3.0
        assert e.xosc and e.xodr and e.logical
        assert e.simulation.xml_status == "valid" and e.simulation.sim_status == "unknown"
        json.dumps(e.logical, allow_nan=False)      # PostgreSQL JSON không nhận NaN/Infinity
        json.dumps(e.detector_config, allow_nan=False)
    braking, ped, cut_in = result.events
    assert cut_in.track_ids == ["83816", "AV"] and cut_in.ego_track_id == "AV" and cut_in.ego_is_proxy is False
    assert 0.0 <= cut_in.start_time <= 0.8 and cut_in.end_time - cut_in.start_time <= 3.0 + 1e-9
    # 4.0.0 (R54): ego là xe bị ảnh hưởng do detector chọn (`other_id`), xe có thật trong log, không phải AV.
    assert braking.track_ids == ["6096", "5204"] and braking.ego_track_id == "5204"
    assert ped.track_ids == ["6586", "6096"] and ped.ego_track_id == "6096"
    for e in (braking, ped):
        assert e.ego_is_proxy is True and "ego_tu_log" in e.tags and "ego_tong_hop" not in e.tags


def test_tags_follow_scenario_library():
    """Tag giống cột `tags` của scenario_library.csv (notebook 03 cell 18), cộng `near_edge`."""
    result, _ = run(make_pipeline())
    braking, ped, cut_in = (e.tags for e in result.events)
    assert cut_in == ["miami", "ego_tu_log", "chen_trai", "near_edge"]          # lat0 > 0 => chen bên trái
    assert braking == ["washington-dc", "ego_tu_log", "duong_cong", "phanh_gap"]
    # R62 (4.4.0): khoảng hở tối đa 20 m (4.3.0: 15 m) nên event bắt đầu ở 52 (4.3.0: 58), cửa sổ lại có đoạn cong
    assert ped == ["washington-dc", "ego_tu_log", "duong_cong"]


@pytest.mark.parametrize("level,synthetic,expected", [
    ("va_cham", False, ["xung_dot_va_cham"]), ("nghiem_trong", False, ["xung_dot_nghiem_trong"]),
    ("nhe", False, []), ("khong", False, []), (None, False, []),
    ("va_cham", True, []),            # ego minh họa: mức xung đột là giả định, không gắn tag (R26a)
])
def test_conflict_tag(level, synthetic, expected):
    from scenariominer.pipeline import conflict_tags
    assert conflict_tags(level, synthetic) == expected


def test_event_types_filter():
    result, _ = run(make_pipeline(), event_types=["pedestrian_crossing"])
    assert {e.event_type for e in result.events} == {"pedestrian_crossing"}


def test_max_scenes_limits_scene_list(tmp_path):
    root = tmp_path / "av2"
    for sid in ("aaaa", "bbbb", "cccc"):
        d = root / "val" / sid
        d.mkdir(parents=True)
        for f in (AV2_ROOT / "val" / SCENE_ID).iterdir():
            shutil.copy(f, d / f.name.replace(SCENE_ID, sid))
    p = RealPipeline(av2_root=root)
    assert [d.name for d in p.list_scenes(root / "val", 2)] == ["aaaa", "bbbb"]


def test_dataset_path_can_point_to_one_scene():
    result, _ = run(make_pipeline(), dataset_path=f"val/{CONFLICT_SCENE_ID}", event_types=["hard_braking"])
    assert result.scene_count == 1 and len(result.events) == 1


def test_scene_error_does_not_fail_run(tmp_path):
    root = tmp_path / "av2"
    good = root / "val" / SCENE_ID
    shutil.copytree(AV2_ROOT / "val" / SCENE_ID, good)
    bad = root / "val" / "ffff"
    bad.mkdir()
    (bad / "scenario_ffff.parquet").write_bytes(b"x")
    (bad / "log_map_archive_ffff.json").write_text("{}", encoding="utf-8")
    p = RealPipeline(av2_root=root)
    p.esmini = None
    result, _ = run(p, event_types=["hard_braking"])
    assert result.scene_count == 1
    assert [(e.scene_id, e.reason.split(":")[0]) for e in result.scene_errors] == [("ffff", "read_error")]
    assert str(tmp_path) not in result.scene_errors[0].reason


@pytest.mark.parametrize("dataset,path", [("custom", "x"), ("av2_val", "../.."), ("av2_train", None)])
def test_invalid_sources_are_data_errors(dataset, path):
    with pytest.raises(PipelineError) as err:
        run(make_pipeline(), dataset=dataset, dataset_path=path)
    assert str(AV2_ROOT) not in str(err.value)


# --- R55: kịch bản gốc trên bản đồ AV2, không quay về đường thẳng ---------------------------------------------
def test_original_scenarios_use_av2_map_without_esmini():
    result, _ = run(make_pipeline())
    assert result.geometry_rejected == []
    assert all(e.logical["road_geometry"] == "av2_c2" for e in result.events)
    assert all("<OpenDRIVE" in e.xodr and "straight" not in e.xodr[:400].lower() for e in result.events)


def test_original_scenarios_store_log_tracks_and_background_pedestrians():
    """R55/R56: kịch bản gốc c2 kèm `log_tracks.json` cùng tên thực thể với `.xosc`; người đi bộ nền là `BgPed*`."""
    from scenariominer.pipeline import LOG_TRACKS_FILE, iter_artifacts

    result, _ = run(make_pipeline())
    peds = 0
    for e in result.events:
        lt = e.log_tracks
        assert lt is not None and LOG_TRACKS_FILE in dict(iter_artifacts(e))
        ents = lt["entities"]
        assert ents["Ego"]["track_id"] == e.ego_track_id and ents["Ego"]["t"][0] == 0.0
        assert ents["Actor"]["kind"] == ("pedestrian" if e.event_type == "pedestrian_crossing" else "car")
        assert lt["map"]["lanes"] and all(len(ln["left"]) >= 2 for ln in lt["map"]["lanes"])
        for name, tr in ents.items():
            assert f'name="{name}"' in e.xosc
            if name.startswith("BgPed"):
                peds += 1
                assert tr["kind"] == "pedestrian"
        named = {tr["track_id"] for tr in ents.values()}
        assert all(o["track_id"] not in named for o in lt["others"])
    assert peds > 0                                     # fixture có người đi bộ quanh các sự kiện


def test_av2_map_build_error_drops_event(monkeypatch):
    from scenariominer.pipeline_core import road_geometry

    def boom(*a, **k):
        raise KeyError("lane")
    monkeypatch.setattr(road_geometry, "build_c2_scenario", boom)
    result, _ = run(make_pipeline())
    assert result.events == []                         # không sinh bản đường thẳng thay thế
    assert [(r["scene_id"], r["event_type"]) for r in result.geometry_rejected] == [
        (CONFLICT_SCENE_ID, "hard_braking"), (CONFLICT_SCENE_ID, "pedestrian_crossing"), (SCENE_ID, "cut_in")]
    assert all(r["reason"] == "Không dựng được kịch bản trên bản đồ AV2 (KeyError)." for r in result.geometry_rejected)
    assert result.geometry_rejected[2]["track_ids"] == ["83816", "AV"]


def test_av2_map_esmini_failure_drops_event(monkeypatch):
    from scenariominer.pipeline_core import generate
    from scenariominer.pipeline_core.generate import SimulationOutcome

    def failed(path, logical, esmini, cfg=None):
        if logical["event_type"] == "cut_in":
            return SimulationOutcome(xml_status="valid", sim_status="failed",
                                     failure_reason="esmini báo lỗi: [error] Invalid waypoint (roadId 2)")
        return SimulationOutcome(xml_status="valid", sim_status="passed")
    monkeypatch.setattr(generate, "simulate_file", failed)
    result, _ = run(make_pipeline())
    assert [e.event_type for e in result.events] == ["hard_braking", "pedestrian_crossing"]
    assert all(e.logical["road_geometry"] == "av2_c2" for e in result.events)
    (rej,) = result.geometry_rejected
    assert rej["event_type"] == "cut_in" and rej["reason"].startswith("esmini chạy kịch bản trên bản đồ AV2 không đạt")
    assert "Invalid waypoint" in rej["reason"] and str(AV2_ROOT) not in rej["reason"]


@pytest.mark.parametrize("line,benign", [
    ("[] [error] GetLaneSectionIdxByS: s 31.133201000000003 is beyond the road length 31.1332", True),
    ("[] [error] GetLaneSectionIdxByS: s 35.2 is beyond the road length 31.1332", False),
    ("[1.200] [error] Failed to find road at other end of the connecting road 29 from road 3", False),
    ("[0.0] [error] Failed to load 3D model car.osgb", True),
])
def test_esmini_rounding_error_at_road_end_is_benign(line, benign):
    from scenariominer.pipeline_core.simulate import is_benign_error
    assert is_benign_error(line) is benign


def test_av2_map_runs_in_esmini_on_fixture_scenes(esmini_path):
    """Cả ba event fixture chạy đạt trên bản đồ AV2. Phanh gấp và người đi bộ ở 0a85bcf8 từng lỗi "Lane id -4/-3
    does not exist": waypoint route lấy số làn ở laneSection khác với chỗ xe đang chạy (route_waypoint)."""
    if esmini_path is None:
        pytest.skip("esmini không có trên máy này (đặt ESMINI_BIN)")
    result, _ = run(make_pipeline(esmini_path))
    assert result.geometry_rejected == []
    assert [e.event_type for e in result.events] == ["hard_braking", "pedestrian_crossing", "cut_in"]
    for e in result.events:
        assert e.logical["road_geometry"] == "av2_c2" and e.simulation.sim_status == "passed", e.simulation.failure_reason
        # người đi bộ nền có trong quỹ đạo esmini để phát lại (R55), cùng tên với log gốc (R56)
        assert {n for n in e.log_tracks["entities"] if n.startswith("BgPed")} == {
            n for n in e.simulation.trajectory["entities"] if n.startswith("BgPed")}
