"""Worker lưu kết quả RealPipeline và API giữ route/payload (T6); custom bị chặn khi dùng pipeline thật."""
import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from scenariominer import main, worker
from scenariominer.config import STORAGE_ROOT
from scenariominer.db import SessionLocal, ensure_schema
from scenariominer.models import Event, Run, Scenario
from scenariominer.pipeline import RealPipeline

AV2_ROOT = Path(__file__).resolve().parent / "fixtures" / "av2"
ENGINEER = {"Authorization": "Bearer demo-engineer"}


@pytest.fixture(autouse=True)
def schema():
    ensure_schema()
    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)


def _new_run(is_mock: bool, event_types=("cut_in", "hard_braking", "pedestrian_crossing"), dataset="av2_val"):
    db = SessionLocal()
    from uuid import uuid4
    run = Run(code=f"RUN-{uuid4().hex[:8].upper()}", name="t", dataset=dataset, dataset_path_ref=None,
              max_scenes=5, event_types=list(event_types), status="queued", step="read", progress=0, is_mock=is_mock)
    db.add(run)
    db.commit()
    db.close()
    return run.id


@pytest.fixture
def no_esmini(monkeypatch, bypass_town05_for_storage_tests):
    def factory(is_mock):
        if is_mock:
            from scenariominer.pipeline import MockPipeline
            return MockPipeline()
        p = RealPipeline(av2_root=AV2_ROOT)
        p.esmini = None
        return p
    monkeypatch.setattr(worker, "get_pipeline", factory)


def test_real_run_goes_queued_running_succeeded(no_esmini):
    run_id = _new_run(is_mock=False)
    worker.process_run(run_id)
    db = SessionLocal()
    run = db.get(Run, run_id)
    assert (run.status, run.step, run.progress) == ("succeeded", "done", 100)
    assert run.scene_count == 2 and run.event_count == 3 and run.error_summary is None
    assert run.processing_seconds is not None
    events = db.query(Event).filter_by(run_id=run_id).order_by(Event.code).all()
    by_type = {e.event_type: e for e in events}
    assert sorted(by_type) == ["cut_in", "hard_braking", "pedestrian_crossing"]
    assert by_type["cut_in"].track_ids == ["83816", "AV"] and by_type["cut_in"].ego_is_proxy is False
    assert by_type["hard_braking"].ego_track_id == "5204" and by_type["pedestrian_crossing"].ego_track_id == "6096"
    assert all(e.detector_version == "4.4.0" and e.confidence is None for e in events)
    assert run.geometry_rejected_count == 0                       # R55: cả ba dựng được trên bản đồ AV2
    assert not (STORAGE_ROOT / "runs" / run_id / "geometry_rejected.json").exists()
    for e in events:
        s = e.scenario
        assert s.status == "draft" and s.xml_status == "valid" and s.sim_status == "unknown"
        assert s.failure_reason and "esmini" in s.failure_reason
        xosc = (STORAGE_ROOT / s.xosc_key).read_text(encoding="utf-8")
        assert "MOCK" not in xosc and "OpenSCENARIO" in xosc
        assert (STORAGE_ROOT / s.xodr_key).is_file()
        assert (STORAGE_ROOT / s.xosc_key).with_name("logical.json").is_file()
    db.close()


def test_mock_branch_still_works(no_esmini):
    run_id = _new_run(is_mock=True, event_types=["cut_in"])
    worker.process_run(run_id)
    db = SessionLocal()
    run = db.get(Run, run_id)
    assert run.status == "succeeded" and run.event_count == 1
    s = db.query(Scenario).filter_by(run_id=run_id).one()
    assert "MOCK" in (STORAGE_ROOT / s.xosc_key).read_text(encoding="utf-8")
    db.close()


def test_draft_parameter_ranges_persist_after_reload(no_esmini):
    run_id = _new_run(is_mock=True, event_types=["pedestrian_crossing"])
    worker.process_run(run_id)
    db = SessionLocal()
    scenario = db.query(Scenario).filter_by(run_id=run_id).first()
    scenario_id = scenario.id
    parameter = scenario.parameters[0]
    key = parameter["key"]
    minimum = parameter["range_min"] + 0.125
    maximum = parameter["range_max"] + 0.25
    db.close()

    with TestClient(main.app) as client:
        response = client.patch(f"/api/v1/scenarios/{scenario_id}", headers=ENGINEER, json={
            "parameters": [{"key": key, "range_min": minimum, "range_max": maximum}],
        })
        assert response.status_code == 200
        saved = next(item for item in response.json()["parameters"] if item["key"] == key)
        assert saved["range_min"] == minimum and saved["range_max"] == maximum
        assert saved["range_source"] == "edited"
        assert response.json()["sim_dirty"] is True

        reloaded = client.get("/api/v1/library?status=draft", headers=ENGINEER)
        persisted = next(item for item in reloaded.json() if item["id"] == scenario_id)
        parameter_after_reload = next(item for item in persisted["parameters"] if item["key"] == key)
        assert parameter_after_reload["range_min"] == minimum
        assert parameter_after_reload["range_max"] == maximum


def test_data_error_fails_run_without_retry(no_esmini):
    run_id = _new_run(is_mock=False, dataset="av2_train")      # fixture không có split train
    worker.process_run(run_id)                                   # PipelineError không raise lại
    db = SessionLocal()
    run = db.get(Run, run_id)
    assert run.status == "failed" and "AV2" in run.error_summary
    assert str(AV2_ROOT) not in run.error_summary
    db.close()


def test_api_payload_and_real_validate(no_esmini, monkeypatch):
    run_id = _new_run(is_mock=False, event_types=["pedestrian_crossing"])
    worker.process_run(run_id)
    with TestClient(main.app) as client:
        rows = client.get(f"/api/v1/runs/{run_id}/events", headers=ENGINEER).json()
        assert len(rows) == 1
        ev, sc = rows[0]["event"], rows[0]["scenario"]
        assert set(ev) == {"id", "code", "event_type", "scene_id", "start_time", "end_time", "confidence"}
        assert ev["confidence"] is None and sc["is_mock"] is False and sc["can_submit"] is False
        keys = {p["key"] for p in sc["parameters"]}
        # 4.0.0: ego là xe thật trong log => có cả tham số phụ thuộc ego (R26a chỉ bỏ khi ego minh họa).
        assert keys == {"start_time", "pedestrian_speed", "crossing_duration", "ego_speed", "initial_distance",
                        "min_distance", "time_to_closest"}
        # Validate Run thật không được gán "passed" kiểu mock khi không có esmini (R12, R14).
        monkeypatch.setattr(main, "ESMINI_BIN", None)
        monkeypatch.setattr("scenariominer.pipeline_core.simulate.shutil.which", lambda name: None)
        out = client.post(f"/api/v1/scenarios/{sc['id']}/validate", headers=ENGINEER).json()
        assert out["xml_status"] == "valid" and out["sim_status"] == "unknown"
        report = client.get(f"/api/v1/runs/{run_id}/report", headers=ENGINEER).json()
        assert report["summary"]["processing_seconds"] is not None and report["metrics"] is None


def test_custom_dataset_denied_with_real_pipeline(monkeypatch):
    monkeypatch.setattr(main, "MOCK_PIPELINE", False)
    with TestClient(main.app) as client:
        r = client.post("/api/v1/runs", headers=ENGINEER, json={
            "name": "x", "dataset": "custom", "dataset_path": "fleet", "max_scenes": 5,
            "event_types": ["cut_in"]})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "DATASET_ACCESS_DENIED"


def test_scene_errors_written_as_artifact(tmp_path, monkeypatch, bypass_town05_for_storage_tests):
    import shutil
    root = tmp_path / "av2"
    shutil.copytree(AV2_ROOT / "val", root / "val")
    bad = root / "val" / "ffff"
    bad.mkdir()
    (bad / "scenario_ffff.parquet").write_bytes(b"x")
    (bad / "log_map_archive_ffff.json").write_text("{}", encoding="utf-8")

    def factory(is_mock):
        p = RealPipeline(av2_root=root)
        p.esmini = None
        return p
    monkeypatch.setattr(worker, "get_pipeline", factory)
    run_id = _new_run(is_mock=False, event_types=["hard_braking"])
    worker.process_run(run_id)
    db = SessionLocal()
    run = db.get(Run, run_id)
    assert run.status == "succeeded" and run.error_summary.startswith("1 scene")
    errors = json.loads((STORAGE_ROOT / "runs" / run_id / "scene_errors.json").read_text(encoding="utf-8"))
    assert errors[0]["scene_id"] == "ffff"
    db.close()


TRAJ = {"dt": 0.05, "duration": 0.05, "actor_kind": "car",
        "entities": {"Ego": {"t": [0.0, 0.05], "x": [0, 1], "y": [0, 0], "h": [0, 0], "speed": [10, 10]},
                     "Actor": {"t": [0.0, 0.05], "x": [30, 30], "y": [3.5, 3.5], "h": [0, 0], "speed": [0, 0]}}}


@pytest.fixture
def fake_sim_trajectory(monkeypatch):
    """esmini giả: simulate_file trả quỹ đạo TRAJ (không cần esmini trên máy test)."""
    from scenariominer.pipeline_core import generate
    real = generate.simulate_file

    def fake(path, logical, esmini, cfg=generate.GENERATOR_CFG):
        out = real(path, logical, None, cfg)
        out.trajectory = TRAJ
        return out
    monkeypatch.setattr(generate, "simulate_file", fake)


def _one_braking_scenario():
    run_id = _new_run(is_mock=False, event_types=("hard_braking",))
    worker.process_run(run_id)
    db = SessionLocal()
    s = db.query(Scenario).filter_by(run_id=run_id).one()
    db.close()
    return s, STORAGE_ROOT / Path(s.xosc_key).with_name("trajectory.json")


def test_worker_stores_trajectory(no_esmini, fake_sim_trajectory):
    _, f = _one_braking_scenario()
    assert json.loads(f.read_text(encoding="utf-8")) == TRAJ


@pytest.mark.parametrize("new_traj,exists_after", [(TRAJ, True), (None, False)])
def test_validate_writes_or_clears_trajectory(monkeypatch, no_esmini, new_traj, exists_after):
    from scenariominer.pipeline_core.generate import SimulationOutcome
    s, f = _one_braking_scenario()
    f.write_text('{"old": true}', encoding="utf-8")
    monkeypatch.setattr(main, "revalidate", lambda *a: SimulationOutcome(
        xml_status="valid", sim_status="passed" if new_traj else "failed", trajectory=new_traj))
    r = TestClient(main.app).post(f"/api/v1/scenarios/{s.id}/validate", headers=ENGINEER)
    assert r.status_code == 202 and f.exists() is exists_after
    if exists_after:
        assert json.loads(f.read_text(encoding="utf-8")) == TRAJ


def test_trajectory_endpoint_returns_sim_road_and_log(no_esmini, fake_sim_trajectory):
    s, _ = _one_braking_scenario()
    r = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/trajectory", headers=ENGINEER)
    assert r.status_code == 200
    body = r.json()
    logical = json.loads((STORAGE_ROOT / Path(s.xosc_key).with_name("logical.json")).read_text(encoding="utf-8"))
    assert body["trajectory"] == TRAJ and body["event_type"] == "hard_braking"
    assert body["road"] == {"lane_width": 3.5, "lanes_per_side": 2, "length": 1500.0}
    assert body["log"]["t"] == logical["log_t"] and body["log"]["rel"] == logical["log_rel"]
    # 4.0.0: ca phanh gấp ở scene 0a85bcf8 (đường cong), ego là xe sau 5204 => sinh trên bản đồ AV2 (c2).
    assert body["ego_is_proxy"] is True and body["curved"] is True and body["road_geometry"] == "av2_c2"
    assert body["ego_track_id"] == "5204"            # xe thật trong log => UI không ghi "xe minh họa"
    assert str(STORAGE_ROOT) not in r.text and str(STORAGE_ROOT).replace("\\", "/") not in r.text


def test_road_and_log_endpoints_for_av2_map_scenario(no_esmini):
    """R56: kịch bản gốc c2 có làn đọc từ `.xodr` và log gốc cùng khung tọa độ."""
    s, _ = _one_braking_scenario()
    client = TestClient(main.app)
    road = client.get(f"/api/v1/scenarios/{s.id}/road", headers=ENGINEER)
    assert road.status_code == 200
    lanes = road.json()["lanes"]
    assert lanes and all(len(ln["polygon"]) >= 4 for ln in lanes)
    assert {ln["type"] for ln in lanes} >= {"driving"}
    log = client.get(f"/api/v1/scenarios/{s.id}/log", headers=ENGINEER)
    assert log.status_code == 200
    body = log.json()
    assert body["entities"]["Ego"]["track_id"] == "5204" and body["map"]["lanes"]
    xs = [p[0] for ln in lanes for p in ln["polygon"]]
    assert min(xs) - 50 <= body["entities"]["Ego"]["x"][0] <= max(xs) + 50    # cùng tọa độ bản đồ AV2
    assert str(STORAGE_ROOT) not in log.text


def test_log_endpoint_missing_file_is_no_log(no_esmini):
    s, _ = _one_braking_scenario()
    (STORAGE_ROOT / Path(s.xosc_key).with_name("log_tracks.json")).unlink()
    r = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/log", headers=ENGINEER)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "NO_LOG"


def test_road_and_log_endpoints_mock_run(no_esmini):
    run_id = _new_run(is_mock=True)
    worker.process_run(run_id)
    db = SessionLocal()
    sid = db.query(Scenario).filter_by(run_id=run_id).first().id
    db.close()
    for part in ("road", "log"):
        r = TestClient(main.app).get(f"/api/v1/scenarios/{sid}/{part}", headers=ENGINEER)
        assert r.status_code == 404 and r.json()["detail"]["code"] == "MOCK_RUN"


def test_trajectory_endpoint_missing_file_is_no_trajectory(no_esmini):
    s, f = _one_braking_scenario()
    assert not f.exists()
    r = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/trajectory", headers=ENGINEER)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "NO_TRAJECTORY"


def test_trajectory_endpoint_mock_run(no_esmini):
    run_id = _new_run(is_mock=True)
    worker.process_run(run_id)
    db = SessionLocal()
    sid = db.query(Scenario).filter_by(run_id=run_id).first().id
    db.close()
    r = TestClient(main.app).get(f"/api/v1/scenarios/{sid}/trajectory", headers=ENGINEER)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "MOCK_RUN"


def test_trajectory_endpoint_unknown_scenario():
    r = TestClient(main.app).get("/api/v1/scenarios/nope/trajectory", headers=ENGINEER)
    assert r.status_code == 404


def _zip_names(content: bytes):
    import io
    import zipfile
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        return z.namelist(), {n: z.read(n) for n in z.namelist()}


def test_working_copy_zip_any_status(no_esmini):
    s, _ = _one_braking_scenario()
    r = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/download", headers=ENGINEER)
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    assert f'filename="{s.code}_ban-nhap_esmini-chua-dat.zip"' in r.headers["content-disposition"]
    names, files = _zip_names(r.content)
    assert names[:5] == [
        f"esmini/{s.code}.xosc", "esmini/straight_road.xodr",
        f"carla/{s.code}.xosc", "carla/straight_road.xodr", "carla/scenariominer_vehicle_control.py",
    ]
    for simulator in ("esmini", "carla"):
        assert b'filepath="straight_road.xodr"' in files[f"{simulator}/{s.code}.xosc"]
        assert b"OpenDRIVE" in files[f"{simulator}/straight_road.xodr"]
    assert b'revMinor="0"' in files[f"carla/{s.code}.xosc"]
    assert b"vehicle.audi.a2" in files[f"carla/{s.code}.xosc"]
    # R40: controller xe gán trong .xosc nằm cùng thư mục, ScenarioRunner nạp theo tên module.
    assert b'value="scenariominer_vehicle_control.py"' in files[f"carla/{s.code}.xosc"]
    assert b"class ScenariominerVehicleControl(NpcVehicleControl)" in files["carla/scenariominer_vehicle_control.py"]
    scene = next((AV2_ROOT / "val").iterdir())
    assert all(files[f"{scene.name}/{p.name}"] == p.read_bytes() for p in scene.iterdir() if p.is_file())


def test_library_zip_still_requires_approval(no_esmini):
    s, _ = _one_braking_scenario()
    r = TestClient(main.app).get(f"/api/v1/library/{s.id}/download?file=zip", headers=ENGINEER)
    assert r.status_code == 403


def test_library_zip_when_approved(no_esmini):
    s, _ = _one_braking_scenario()
    db = SessionLocal()
    row = db.get(Scenario, s.id)
    row.status, row.sim_status = "approved", "passed"
    db.commit()
    db.close()
    r = TestClient(main.app).get(f"/api/v1/library/{s.id}/download?file=zip", headers=ENGINEER)
    assert r.status_code == 200
    assert f'filename="{s.code}_da-duyet.zip"' in r.headers["content-disposition"]
    names, files = _zip_names(r.content)
    assert names[:5] == [
        f"esmini/{s.code}.xosc", "esmini/straight_road.xodr",
        f"carla/{s.code}.xosc", "carla/straight_road.xodr", "carla/scenariominer_vehicle_control.py",
    ]
    scene = next((AV2_ROOT / "val").iterdir())
    assert all(files[f"{scene.name}/{p.name}"] == p.read_bytes() for p in scene.iterdir() if p.is_file())


def test_zip_reports_missing_source_log(no_esmini):
    s, _ = _one_braking_scenario()
    db = SessionLocal()
    db.get(Event, s.event_id).scene_id = "missing-scene"
    db.commit()
    db.close()
    r = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/download", headers=ENGINEER)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "SOURCE_LOG_UNAVAILABLE"


@pytest.mark.parametrize("direct_scene", [False, True])
def test_zip_preserves_nested_source_log(no_esmini, monkeypatch, tmp_path, direct_scene):
    s, _ = _one_braking_scenario()
    scene = tmp_path / "val" / "original-log"
    (scene / "nested").mkdir(parents=True)
    (scene / "nested" / "data.bin").write_bytes(b"\x00\xff")
    monkeypatch.setattr(main, "AV2_DATA_ROOT", tmp_path)
    db = SessionLocal()
    db.get(Event, s.event_id).scene_id = scene.name
    db.get(Run, s.run_id).dataset_path_ref = "val/original-log" if direct_scene else "val"
    db.commit()
    db.close()
    r = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/download", headers=ENGINEER)
    assert r.status_code == 200
    assert _zip_names(r.content)[1]["original-log/nested/data.bin"] == b"\x00\xff"


def test_zip_rejects_dataset_path_outside_root(no_esmini, monkeypatch, tmp_path):
    s, _ = _one_braking_scenario()
    root = tmp_path / "av2"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.setattr(main, "AV2_DATA_ROOT", root)
    db = SessionLocal()
    db.get(Run, s.run_id).dataset_path_ref = str(outside)
    db.commit()
    db.close()
    response = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/download", headers=ENGINEER)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "SOURCE_LOG_UNAVAILABLE"


def test_zip_limits_entries_and_closes_temporary_file(no_esmini, monkeypatch, tmp_path):
    s, _ = _one_braking_scenario()
    scene = tmp_path / "val" / "original-log"
    scene.mkdir(parents=True)
    (scene / "one").write_bytes(b"one")
    (scene / "two").write_bytes(b"two")
    monkeypatch.setattr(main, "AV2_DATA_ROOT", tmp_path)
    db = SessionLocal()
    db.get(Event, s.event_id).scene_id = scene.name
    db.commit()
    db.close()
    original_temporary_file = main.tempfile.TemporaryFile
    opened = []

    def temporary_file(*args, **kwargs):
        f = original_temporary_file(*args, **kwargs)
        opened.append(f)
        return f

    monkeypatch.setattr(main.tempfile, "TemporaryFile", temporary_file)
    monkeypatch.setattr(main, "_MAX_SOURCE_LOG_ENTRIES", 1)
    response = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/download", headers=ENGINEER)
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "SOURCE_LOG_TOO_LARGE"
    assert opened[-1].closed
    monkeypatch.setattr(main, "_MAX_SOURCE_LOG_ENTRIES", 2)
    response = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/download", headers=ENGINEER)
    assert response.status_code == 200
    assert _zip_names(response.content)[1]["original-log/two"] == b"two"
    assert opened[-1].closed


def test_zip_rejects_scene_file_symlink(no_esmini, monkeypatch, tmp_path):
    s, _ = _one_braking_scenario()
    scene = tmp_path / "val" / "original-log"
    scene.mkdir(parents=True)
    outside = tmp_path / "secret"
    outside.write_text("secret", encoding="utf-8")
    try:
        (scene / "link").symlink_to(outside)
    except OSError:
        pytest.skip("symlinks are unavailable")
    monkeypatch.setattr(main, "AV2_DATA_ROOT", tmp_path)
    db = SessionLocal()
    db.get(Event, s.event_id).scene_id = scene.name
    db.commit()
    db.close()
    response = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/download", headers=ENGINEER)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "SOURCE_LOG_UNAVAILABLE"


@pytest.mark.skipif(os.name != "posix", reason="POSIX directory descriptors required")
def test_zip_rejects_file_replaced_by_symlink_during_open(monkeypatch, tmp_path):
    import zipfile

    scene = tmp_path / "val" / "scene"
    scene.mkdir(parents=True)
    source = scene / "data"
    source.write_bytes(b"safe")
    outside = tmp_path / "secret"
    outside.write_bytes(b"private")
    original_open = os.open

    def replace_before_open(path, flags, *args, **kwargs):
        if path == "data" and kwargs.get("dir_fd") is not None:
            source.unlink()
            source.symlink_to(outside)
        return original_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(main.os, "open", replace_before_open)
    with zipfile.ZipFile(tmp_path / "result.zip", "w") as archive:
        with pytest.raises(OSError):
            main._zip_source_directory(archive, scene, tmp_path)


def test_working_copy_zip_mock_run(no_esmini):
    run_id = _new_run(is_mock=True)
    worker.process_run(run_id)
    db = SessionLocal()
    sid = db.query(Scenario).filter_by(run_id=run_id).first().id
    db.close()
    r = TestClient(main.app).get(f"/api/v1/scenarios/{sid}/download", headers=ENGINEER)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "MOCK_RUN"


def test_working_copy_zip_rejects_key_outside_storage(no_esmini):
    s, _ = _one_braking_scenario()
    outside = (STORAGE_ROOT / ".." / "outside.xosc").resolve()
    outside.write_text("<secret/>", encoding="utf-8")
    db = SessionLocal()
    db.get(Scenario, s.id).xosc_key = "../outside.xosc"
    db.commit()
    db.close()
    r = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/download", headers=ENGINEER)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "ARTIFACT_NOT_FOUND"


def test_cors_allows_lan_web_origin():
    r = TestClient(main.app).get("/health", headers={"Origin": "http://192.168.1.3:3000"})
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == "http://192.168.1.3:3000"


def test_cors_rejects_public_web_origin():
    r = TestClient(main.app).get("/health", headers={"Origin": "http://evil.example:3000"})
    assert r.headers.get("access-control-allow-origin") is None


def test_cors_exposes_zip_filename_header(no_esmini):
    """Web (:3000) gọi API (:8000) khác origin: phải expose Content-Disposition để lấy tên file zip."""
    s, _ = _one_braking_scenario()
    r = TestClient(main.app).get(f"/api/v1/scenarios/{s.id}/download",
                                 headers={**ENGINEER, "Origin": "http://localhost:3000"})
    assert r.status_code == 200
    assert "content-disposition" in r.headers.get("access-control-expose-headers", "").lower()


def test_worker_records_av2_map_rejections(no_esmini, monkeypatch):
    """R55: event không dựng được trên bản đồ AV2 bị bỏ, Run ghi số đếm và lý do (không path)."""
    from scenariominer.pipeline_core import road_geometry

    def boom(*a, **k):
        raise ValueError("no lane")
    monkeypatch.setattr(road_geometry, "build_c2_scenario", boom)
    run_id = _new_run(is_mock=False)
    worker.process_run(run_id)
    db = SessionLocal()
    run = db.get(Run, run_id)
    assert run.status == "succeeded" and run.event_count == 0 and run.geometry_rejected_count == 3
    assert db.query(Event).filter_by(run_id=run_id).count() == 0
    rows = json.loads((STORAGE_ROOT / "runs" / run_id / "geometry_rejected.json").read_text(encoding="utf-8"))
    assert sorted(r["event_type"] for r in rows) == ["cut_in", "hard_braking", "pedestrian_crossing"]
    assert str(AV2_ROOT) not in json.dumps(rows, ensure_ascii=False)
    db.close()
    body = TestClient(main.app).get(f"/api/v1/runs/{run_id}", headers=ENGINEER).json()
    assert body["geometry_rejected_count"] == 3
