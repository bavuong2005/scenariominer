"""R57–R59: hai loại mới `oncoming_intrusion` và `cut_out` (detector 4.1.0).

Fixture: hai scene AV2 val thật ở `fixtures/av2_new_types/val/` (thư mục riêng để không đổi số scene
của các test dùng `fixtures/av2/`).
"""
import io
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from scenariominer import main
from scenariominer import town05_admission as admission
from scenariominer.config import STORAGE_ROOT
from scenariominer.db import SessionLocal, ensure_schema
from scenariominer.models import Event, Run, Scenario
from scenariominer.pipeline import RealPipeline, library_tags
from scenariominer.pipeline_core import DETECTOR_VERSION, EVENT_TYPES
from scenariominer.pipeline_core.carla_review import CarlaTypeUnsupportedError, compile_carla_xosc
from scenariominer.pipeline_core.detect import process_scenario
from scenariominer.pipeline_core.logical import GENERATOR_CFG, extract_logical
from scenariominer.pipeline_core.parameters import build_parameters
from scenariominer.pipeline_core.validators import validate_concrete
from scenariominer.pipeline_core.xosc_gen import build_xosc

ROOT = Path(__file__).resolve().parent / "fixtures" / "av2_new_types"
ONCOMING_SCENE = "1c5366b6-efeb-4a05-95e1-bb316879c098"   # xe 32364 lấn sang làn của AV
CUT_OUT_SCENE = "0ba5f37c-1800-4b33-8e71-6ec1fc384337"    # AV tách làn, lộ xe 151162 trước xe 151143
ENGINEER = {"Authorization": "Bearer demo-engineer"}
REVIEWER = {"Authorization": "Bearer demo-reviewer"}


def _scene(scene_id, kind):
    result = process_scenario(ROOT / "val" / scene_id, event_types=[kind])
    events = [e for e in result.events if e["event_type"] == kind]
    assert len(events) == 1, events
    ev = dict(events[0], event_id=f"{scene_id}-0", scene_id=scene_id)
    return ev, result


def test_version_and_types():
    assert DETECTOR_VERSION == "4.4.0"
    assert set(EVENT_TYPES) == {"cut_in", "hard_braking", "pedestrian_crossing", "oncoming_intrusion", "cut_out"}
    assert main.EVENT_TYPES == set(EVENT_TYPES)


# ---------------------------------------------------------------- detector

def test_oncoming_intrusion_detected_with_affected_vehicle():
    ev, _ = _scene(ONCOMING_SCENE, "oncoming_intrusion")
    assert ev["actor_id"] == "32364" and ev["other_id"] == "AV"
    assert ev["intrusion_depth"] >= 1.0
    assert ev["min_ttc"] <= 5.0


def test_cut_out_detected_with_obstacle():
    ev, _ = _scene(CUT_OUT_SCENE, "cut_out")
    assert (ev["actor_id"], ev["other_id"], ev["obstacle_id"]) == ("AV", "151143", "151162")
    assert ev["min_ttc"] <= 4.0 and ev["lateral_move"] >= 1.5


def test_old_types_unaffected_by_new_detectors():
    # Hai scene mới không đổi kết quả ba loại cũ khi chỉ chọn ba loại cũ.
    for scene_id in (ONCOMING_SCENE, CUT_OUT_SCENE):
        old = process_scenario(ROOT / "val" / scene_id, event_types=["cut_in", "hard_braking", "pedestrian_crossing"])
        assert all(e["event_type"] in ("cut_in", "hard_braking", "pedestrian_crossing") for e in old.events)


# ---------------------------------------------------------------- logic, tham số, .xosc đường thẳng

def test_oncoming_logical_parameters_and_straight_xosc(tmp_path):
    ev, result = _scene(ONCOMING_SCENE, "oncoming_intrusion")
    lg = extract_logical(ev, result.trk)
    assert len(lg["actor_path"]) >= 2 and lg["intrusion_depth"] >= 1.0
    keys = {p["key"] for p in build_parameters(lg)}
    assert {"intrusion_depth", "initial_gap", "ego_speed", "actor_speed"} <= keys
    validate_concrete(lg)   # nâng ValueError nếu sai
    build_xosc(lg).write_xml(str(tmp_path / "s.xosc"))
    text = (tmp_path / "s.xosc").read_text(encoding="utf-8")
    assert "FollowTrajectoryAction" in text and 'description="oncoming_intrusion_' in text


def test_cut_out_logical_has_obstacle_and_straight_xosc(tmp_path):
    ev, result = _scene(CUT_OUT_SCENE, "cut_out")
    lg = extract_logical(ev, result.trk)
    assert lg["obstacle_id"] == "151162" and lg["obstacle_gap0"] > lg["gap0"]
    assert lg["exit_side"] in ("left", "right")
    assert {"obstacle_gap", "lane_change_duration", "start_time"} <= {p["key"] for p in build_parameters(lg)}
    validate_concrete(lg)   # nâng ValueError nếu sai
    build_xosc(lg).write_xml(str(tmp_path / "s.xosc"))
    text = (tmp_path / "s.xosc").read_text(encoding="utf-8")
    assert 'name="Obstacle"' in text and "LaneChangeAction" in text
    assert ("tach_trai" if lg["exit_side"] == "left" else "tach_phai") in library_tags(lg, GENERATOR_CFG)


def test_carla_compile_refuses_oncoming(tmp_path):
    ev, result = _scene(ONCOMING_SCENE, "oncoming_intrusion")
    build_xosc(extract_logical(ev, result.trk)).write_xml(str(tmp_path / "s.xosc"))
    with pytest.raises(CarlaTypeUnsupportedError):
        compile_carla_xosc((tmp_path / "s.xosc").read_bytes())


def test_carla_compile_accepts_cut_out(tmp_path):
    ev, result = _scene(CUT_OUT_SCENE, "cut_out")
    build_xosc(extract_logical(ev, result.trk)).write_xml(str(tmp_path / "s.xosc"))
    assert b'name="Obstacle"' in compile_carla_xosc((tmp_path / "s.xosc").read_bytes())


# ---------------------------------------------------------------- esmini trên bản đồ AV2 (c2)

@pytest.mark.parametrize("kind", ["oncoming_intrusion", "cut_out"])
def test_real_pipeline_c2_esmini(kind, esmini_path):
    if esmini_path is None:
        pytest.skip("esmini không có trên máy này (đặt ESMINI_BIN)")
    p = RealPipeline(av2_root=ROOT)
    p.esmini = esmini_path
    result = p.run(run_id="r-new", dataset="av2_val", dataset_path=None, max_scenes=5,
                   event_types=[kind], progress=lambda *_: None)
    assert [e.event_type for e in result.events] == [kind]
    e = result.events[0]
    assert e.detector_version == "4.4.0"
    assert e.logical["road_geometry"] == "av2_c2"
    assert e.simulation.sim_status == "passed", e.simulation.failure_reason
    entities = e.simulation.trajectory["entities"]
    assert {"Ego", "Actor"} <= set(entities)
    if kind == "cut_out":
        assert "Obstacle" in entities and e.logical["obstacle_id"] in e.track_ids
    else:
        assert "town05_chua_ho_tro" in e.tags


# ---------------------------------------------------------------- API (R59)

@pytest.fixture
def stored():
    ensure_schema()
    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)

    def make(kind, status="draft"):
        scene = ONCOMING_SCENE if kind == "oncoming_intrusion" else CUT_OUT_SCENE
        ev, result = _scene(scene, kind)
        lg = extract_logical(ev, result.trk)
        with SessionLocal() as db:
            run = Run(code=f"RUN-{uuid4().hex[:8].upper()}", name="new types", dataset="av2_val", max_scenes=1,
                      event_types=[kind], status="succeeded", step="done", progress=100, is_mock=False)
            db.add(run)
            db.flush()
            event = Event(code=f"EVT-{uuid4().hex[:8].upper()}", run_id=run.id, event_type=kind,
                          scene_id=scene, start_time=1.0, end_time=3.0)
            db.add(event)
            db.flush()
            sid = str(uuid4())
            directory = STORAGE_ROOT / "scenarios" / sid
            directory.mkdir(parents=True)
            build_xosc(lg).write_xml(str(directory / "scenario.xosc"))
            (directory / "straight_road.xodr").write_text("<OpenDRIVE/>", encoding="utf-8")
            (directory / "logical.json").write_text(json.dumps(lg), encoding="utf-8")
            db.add(Scenario(id=sid, code=f"SCN-{uuid4().hex[:8].upper()}", event_id=event.id, run_id=run.id,
                            parameters=build_parameters(lg), tags=[], status=status,
                            xosc_key=f"scenarios/{sid}/scenario.xosc", xodr_key=f"scenarios/{sid}/straight_road.xodr",
                            xml_status="valid", sim_status="passed"))
            db.commit()
        return sid
    return make


@pytest.mark.parametrize("kind", ["oncoming_intrusion", "cut_out"])
def test_batch_suggest_and_assist_refuse_new_types(stored, kind):
    sid = stored(kind)
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/variants/batch", headers=ENGINEER, json={"count": 5})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "VARIANT_TYPE_UNSUPPORTED"
        r = client.post(f"/api/v1/scenarios/{sid}/variants/suggest", headers=ENGINEER, json={"count": 5})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "VARIANT_TYPE_UNSUPPORTED"
        r = client.post(f"/api/v1/scenarios/{sid}/parameter-assist", headers=ENGINEER,
                        json={"prompt": "nguy hiểm hơn"})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "ASSIST_TYPE_UNSUPPORTED"


@pytest.mark.parametrize("simulator", ["carla", "carla_opendrive"])
def test_carla_review_refused_for_oncoming(stored, monkeypatch, simulator):
    monkeypatch.setattr(main, "CARLA_REVIEW_ENABLED", True)
    sid = stored("oncoming_intrusion", status="submitted")
    with TestClient(main.app) as client:
        r = client.post(f"/api/v1/scenarios/{sid}/review-simulations", headers=REVIEWER, json={"simulator": simulator})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "CARLA_TYPE_UNSUPPORTED"


def _zip(sid, monkeypatch):
    monkeypatch.setattr(main, "_add_source_log", lambda z, s: None)
    with TestClient(main.app) as client:
        r = client.get(f"/api/v1/scenarios/{sid}/download", headers=ENGINEER)
    assert r.status_code == 200, r.text
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        return {n: z.read(n) for n in z.namelist()}


def test_zip_oncoming_has_readme_instead_of_carla(stored, monkeypatch):
    files = _zip(stored("oncoming_intrusion"), monkeypatch)
    carla = sorted(n for n in files if n.startswith("carla/"))
    assert carla == ["carla/README.txt"] and "R59" in files["carla/README.txt"].decode("utf-8")
    assert any(n.startswith("esmini/") and n.endswith(".xosc") for n in files)


def test_zip_cut_out_has_carla(stored, monkeypatch):
    files = _zip(stored("cut_out"), monkeypatch)
    assert "carla/scenariominer_vehicle_control.py" in files
    assert "carla/README.txt" not in files


# ---------------------------------------------------------------- Town05 preflight (R59)

def test_admission_skips_oncoming_and_keeps_it(monkeypatch, tmp_path):
    monkeypatch.setattr(admission, "STORAGE_ROOT", tmp_path)
    monkeypatch.setattr(admission, "admission_endpoint", lambda *_: (_ for _ in ()).throw(AssertionError("no CARLA")))
    item = SimpleNamespace(event_type="oncoming_intrusion", scene_id="s", track_ids=["1", "AV"],
                           logical={"duration": 3.0, "event_id": "e"}, xosc="x", xodr="r")
    result = SimpleNamespace(events=[item], processing_seconds=0.0)
    admission.admit_town05("run-x", result, lambda *_: None)
    assert result.events == [item] and result.town05_filtered == 0
    report = json.loads(next(tmp_path.glob("runs/run-x/town05/*/admission.json")).read_text(encoding="utf-8"))
    assert report["skipped_count"] == 1
    assert report["candidates"][0]["status"] == "skipped"
    assert report["candidates"][0]["code"] == "TOWN05_TYPE_UNSUPPORTED"
