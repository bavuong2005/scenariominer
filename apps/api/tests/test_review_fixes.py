"""Các lỗi do code-review PR #6: esmini lỗi không được làm mất .xosc / trả 500; không lộ path; payload có ego."""
import io
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from scenariominer import main, worker
from scenariominer.config import STORAGE_ROOT
from scenariominer.db import SessionLocal, ensure_schema
from scenariominer.models import ReviewSimulation, Run, Scenario
from scenariominer.pipeline import RealPipeline
from scenariominer.pipeline_core import generate
from scenariominer.pipeline_core.carla_review import (
    CAMERA_VIEWS,
    CONTROLLER_FILE,
    CONTROLLER_MODULE,
    TOWN,
    VEHICLE_MODEL,
    CarlaReviewError,
    _camera,
    _load_review_world,
    speed_profile,
    write_controller,
)
from scenariominer.pipeline_core.detect import process_scenario
from scenariominer.pipeline_core.logical import extract_logical

AV2_ROOT = Path(__file__).resolve().parent / "fixtures" / "av2"
ENGINEER = {"Authorization": "Bearer demo-engineer"}
REVIEWER = {"Authorization": "Bearer demo-reviewer"}
FAKE_ESMINI = Path(__file__)   # chỉ cần là file tồn tại; run_esmini bị thay thế trong test


def test_scrub_paths_keeps_file_name_only():
    posix = "[error] Failed to load /var/lib/scenariominer/artifacts/scenarios/ab/straight_road.xodr | x"
    win = "[error] cannot open C:\\Users\\Admin\\tmp\\scenario.xosc end"
    assert generate.scrub_paths(posix) == "[error] Failed to load straight_road.xodr | x"
    assert generate.scrub_paths(win) == "[error] cannot open scenario.xosc end"
    assert generate.scrub_paths("[error] 3d model missing 1.5/2 ok") == "[error] 3d model missing 1.5/2 ok"


def test_failure_reason_has_no_absolute_path(monkeypatch, tmp_path):
    def fake(*a, **k):
        return dict(returncode=1, xml_valid=False, sim_ok=False, log="", sim=None,
                    errors="[error] Failed to load /var/lib/x/y/straight_road.xodr")
    monkeypatch.setattr(generate, "run_esmini", fake)
    out = generate.simulate_file(tmp_path / "a.xosc", {"duration": 5.0}, FAKE_ESMINI)
    assert out.sim_status == "failed" and "/var/lib" not in out.failure_reason
    assert "straight_road.xodr" in out.failure_reason


@pytest.mark.parametrize("exc,sim_status,reason", [
    (subprocess.TimeoutExpired("esmini", 120), "failed", generate.ESMINI_TIMEOUT),
    (FileNotFoundError("dat2csv"), "unknown", generate.ESMINI_UNAVAILABLE),
])
def test_esmini_failure_becomes_outcome_not_exception(monkeypatch, tmp_path, exc, sim_status, reason):
    def boom(*a, **k):
        raise exc
    monkeypatch.setattr(generate, "run_esmini", boom)
    out = generate.simulate_file(tmp_path / "a.xosc", {"duration": 5.0}, FAKE_ESMINI)
    assert (out.sim_status, out.failure_reason) == (sim_status, reason)


def test_generated_files_survive_esmini_timeout(monkeypatch, scene_dir):
    sr = process_scenario(scene_dir)
    ev = next(e for e in sr.events if e["event_type"] == "cut_in")
    ev["event_id"] = "e0"
    logical = extract_logical(ev, sr.trk)

    def boom(*a, **k):
        raise subprocess.TimeoutExpired("esmini", 120)
    monkeypatch.setattr(generate, "run_esmini", boom)
    g = generate.generate_and_simulate(logical, FAKE_ESMINI)
    assert g.xosc and g.xodr, "đã sinh xong thì phải giữ .xosc/.xodr"
    assert g.simulation.sim_status == "failed" and g.simulation.failure_reason == generate.ESMINI_TIMEOUT


@pytest.fixture
def real_scenario(monkeypatch, bypass_town05_for_storage_tests):
    ensure_schema()
    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)

    def factory(is_mock):
        p = RealPipeline(av2_root=AV2_ROOT)
        p.esmini = None
        return p
    monkeypatch.setattr(worker, "get_pipeline", factory)
    from uuid import uuid4
    db = SessionLocal()
    run = Run(code=f"RUN-{uuid4().hex[:8].upper()}", name="t", dataset="av2_val", dataset_path_ref=None,
              max_scenes=5, event_types=["pedestrian_crossing"], status="queued", step="read", progress=0,
              is_mock=False)
    db.add(run)
    db.commit()
    run_id = run.id
    db.close()
    worker.process_run(run_id)
    with TestClient(main.app) as client:
        rows = client.get(f"/api/v1/runs/{run_id}/events", headers=ENGINEER).json()
        yield client, rows[0]["scenario"]


@pytest.mark.parametrize("completed", [True, False])
def test_map_load_timeout_rechecks_world(completed):
    old = Mock()
    old.get_map.return_value.name = "Carla/Maps/Town10HD_Opt"
    loaded = Mock()
    loaded.get_map.return_value.name = "Carla/Maps/" + TOWN
    client = Mock()
    client.get_world.side_effect = [old, loaded if completed else old]
    client.load_world.side_effect = RuntimeError("RPC timeout")
    if completed:
        assert _load_review_world(client) is loaded
    else:
        with pytest.raises(CarlaReviewError):
            _load_review_world(client)
    client.load_world.assert_called_once_with(TOWN)
    client.set_timeout.assert_any_call(60)
    assert client.set_timeout.call_args.args == (8,)


def test_ready_map_is_not_reloaded():
    client = Mock()
    client.get_world.return_value.get_map.return_value.name = "Carla/Maps/" + TOWN
    _load_review_world(client)
    client.load_world.assert_not_called()


def _zip_carla_xosc(client, sc):
    """Bản CARLA trong ZIP tải về. Scenario dựng trên bản đồ AV2 (`road_geometry = av2_c2`) được xuất CARLA từ
    bản đường thẳng dựng lại từ logical.json, nên đọc qua endpoint thay vì compile file esmini đã lưu."""
    r = client.get(f"/api/v1/scenarios/{sc['id']}/download", headers=ENGINEER)
    assert r.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        return ET.fromstring(z.read(next(n for n in z.namelist() if n.startswith("carla/") and n.endswith(".xosc"))))


def test_carla_export_uses_dry_daylight(real_scenario):
    root = _zip_carla_xosc(*real_scenario)
    weather = root.find(".//Environment/Weather")
    assert weather.get("cloudState") == "free"
    assert float(weather.find("Sun").get("intensity")) == 0.9
    assert float(weather.find("Sun").get("elevation")) > 0
    assert weather.find("Precipitation").get("precipitationType") == "dry"


def test_carla_export_assigns_full_brake_controller_to_cars(real_scenario):
    root = _zip_carla_xosc(*real_scenario)
    cars = [o.get("name") for o in root.findall("./Entities/ScenarioObject") if o.find("Vehicle") is not None]
    assert cars
    # R40: Audi A2 không bó cứng khi phanh ở tốc độ thấp như Tesla Model 3.
    assert VEHICLE_MODEL == "vehicle.audi.a2"
    assert {v.get("name") for v in root.iter("Vehicle")} == {VEHICLE_MODEL}
    for name in cars:
        private = root.find(f"./Storyboard/Init/Actions/Private[@entityRef='{name}']")
        controller = private[0].find("./ControllerAction")
        assert controller is not None                      # trước Teleport/Speed của cùng actor
        props = {p.get("name"): p.get("value") for p in controller.iter("Property")}
        assert {k: props[k] for k in ("module", "max_brake")} == {"module": CONTROLLER_MODULE, "max_brake": "1.0"}
        knots = [tuple(map(float, item.split(":"))) for item in props["speed_profile"].split()]
        init = float(private.find(".//SpeedAction//AbsoluteTargetSpeed").get("value"))
        assert knots[0] == (0.0, pytest.approx(init, abs=1e-3))
        assert all(a[0] <= b[0] for a, b in zip(knots, knots[1:]))
        override = controller.find("OverrideControllerValueAction")   # parser ScenarioRunner duyệt khối này
        assert {c.tag for c in override} == {"Throttle", "Brake", "Clutch", "ParkingBrake", "SteeringWheel", "Gear"}
        assert all(c.get("active") == "false" for c in override)
    walkers = [o.get("name") for o in root.findall("./Entities/ScenarioObject") if o.find("Pedestrian") is not None]
    for name in walkers:                                   # người đi bộ giữ PedestrianControl mặc định
        assert root.find(f"./Storyboard/Init/Actions/Private[@entityRef='{name}']//ControllerAction") is None


def _xosc(events, init=10.0):
    """Minimal storyboard: one Act per (start time, target, shape, dimension, value) speed event for Actor."""
    acts = "".join(f"""<Act name="a{i}"><ManeuverGroup name="g{i}"><Actors><EntityRef entityRef="Actor"/></Actors>
      <Maneuver name="m{i}"><Event name="e{i}" priority="overwrite"><Action name="s{i}"><PrivateAction><LongitudinalAction>
      <SpeedAction><SpeedActionDynamics dynamicsShape="{shape}" value="{value}" dynamicsDimension="{dim}"/>
      <SpeedActionTarget><AbsoluteTargetSpeed value="{v}"/></SpeedActionTarget></SpeedAction></LongitudinalAction>
      </PrivateAction></Action><StartTrigger><ConditionGroup><Condition name="c{i}" delay="0" conditionEdge="none">
      <ByValueCondition><SimulationTimeCondition value="{t}" rule="greaterThan"/></ByValueCondition></Condition>
      </ConditionGroup></StartTrigger></Event></Maneuver></ManeuverGroup></Act>"""
                   for i, (t, v, shape, dim, value) in enumerate(events))
    return ET.fromstring(f"""<OpenSCENARIO><Storyboard><Init><Actions><Private entityRef="Actor"><PrivateAction>
      <LongitudinalAction><SpeedAction><SpeedActionDynamics dynamicsShape="step" value="0" dynamicsDimension="time"/>
      <SpeedActionTarget><AbsoluteTargetSpeed value="{init}"/></SpeedActionTarget></SpeedAction></LongitudinalAction>
      </PrivateAction></Private></Actions></Init><Story name="s">{acts}</Story></Storyboard></OpenSCENARIO>""")


def test_speed_profile_follows_linear_ramps_like_esmini():
    # Hard braking: ramp 10 → 6 trong 2 s, bị event phanh ghi đè lúc 1 s (đang ở 8), phanh 3 m/s² về 2, rồi bậc về 0.
    root = _xosc([(0.05, 6.0, "linear", "time", 2.0), (1.05, 2.0, "linear", "rate", 3.0), (4.0, 0.0, "step", "time", 0)])
    knots = speed_profile(root, "Actor")
    assert knots[0] == (0.0, 10.0) and knots[1] == (0.05, 10.0)
    assert knots[2] == (1.05, pytest.approx(8.0))                       # cắt ramp đang chạy tại thời điểm ghi đè
    assert knots[3] == (pytest.approx(1.05 + 2.0), 2.0)                  # (8 − 2) / 3 m/s² = 2 s
    assert knots[-1][1] == 0.0 and knots[-1][0] == pytest.approx(4.001)
    assert speed_profile(root, "Ego") is None                            # không có Init speed


def test_speed_profile_skips_unsupported_triggers():
    root = _xosc([(1.0, 5.0, "sinusoidal", "time", 1.0)])
    assert speed_profile(root, "Actor") is None
    root = _xosc([(1.0, 5.0, "linear", "time", 1.0)])
    root.find(".//SimulationTimeCondition").tag = "SpeedCondition"
    assert speed_profile(root, "Actor") is None


def test_controller_module_matches_scenario_runner_naming(tmp_path):
    # ActorControl: class = tên module viết hoa từng phần, bỏ "_"; file phải nằm cạnh .xosc.
    copied = write_controller(tmp_path)
    assert copied.name == CONTROLLER_MODULE and copied.read_bytes() == CONTROLLER_FILE.read_bytes()
    class_name = CONTROLLER_MODULE.split(".")[0].title().replace("_", "")
    assert f"class {class_name}(NpcVehicleControl)" in copied.read_text(encoding="utf-8")
    assert '"max_brake": self._max_brake' in copied.read_text(encoding="utf-8")


def test_controller_passes_brake_limit_and_follows_profile(monkeypatch):
    """Nạp chính file controller với ScenarioRunner/agents giả: không cần CARLA trong CI."""
    import importlib.util
    import sys
    import types

    planner_args, clock, steps = {}, {"t": 0.0}, []

    class LocalPlanner:
        def __init__(self, actor, opt_dict):
            planner_args.update(opt_dict)

    class BasicControl:
        _waypoints, _target_speed = [], 0.0

        def __init__(self, actor):
            self._actor = actor

    class NpcVehicleControl(BasicControl):
        _args = {"K_P": 1.0}

        def run_step(self):
            steps.append(self._target_speed)

    class Actor:
        def __init__(self):
            self.physics = SimpleNamespace(forward_gears=[1, 2, 3, 4, 5], final_ratio=3.93, max_rpm=6300.0,
                                           gear_switch_time=0.1, torque_curve=[])
            self.applied = None

        def get_physics_control(self):
            return self.physics

        def apply_physics_control(self, physics):
            self.applied = physics

    stubs = {
        "carla": {"GearPhysicsControl": lambda **kw: SimpleNamespace(**kw), "Vector2D": lambda x, y: (x, y)},
        "agents.navigation.local_planner": {"LocalPlanner": LocalPlanner},
        "srunner.scenariomanager.actorcontrols.basic_control": {"BasicControl": BasicControl},
        "srunner.scenariomanager.actorcontrols.npc_vehicle_control": {"NpcVehicleControl": NpcVehicleControl},
        "srunner.scenariomanager.timer": {"GameTime": SimpleNamespace(get_time=lambda: clock["t"])},
    }
    for name, attrs in stubs.items():
        monkeypatch.setitem(sys.modules, name, types.SimpleNamespace(**attrs))
    spec = importlib.util.spec_from_file_location("scenariominer_vehicle_control", CONTROLLER_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cls = getattr(module, CONTROLLER_MODULE.split(".")[0].title().replace("_", ""))

    actor = Actor()
    control = cls(actor, {"max_brake": "1.0", "speed_profile": "0:10 1:10 3:4"})
    assert planner_args["max_brake"] == 1.0
    # Hệ truyền động một cấp (R40): A2 không còn tụt về số 1 sau khi được đặt vận tốc.
    gears = actor.applied.forward_gears
    assert len(gears) == 1 and gears[0].ratio == 1.0
    assert (actor.applied.final_ratio, actor.applied.max_rpm, actor.applied.gear_switch_time) == (9.0, 15000.0, 0.0)
    assert actor.applied.torque_curve[0] == (0.0, 743.0)
    for clock["t"] in (0.5, 2.0, 9.0):
        control.run_step()
    assert steps == [10.0, pytest.approx(7.0), 4.0]                    # ramp 10 → 4 trong 2 s
    cls(Actor(), {"max_brake": "abc"})
    assert planner_args["max_brake"] == module.DEFAULT_MAX_BRAKE
    assert module.parse_profile("bad") == []


def test_all_cameras_use_same_daylight_exposure():
    carla = SimpleNamespace(
        Transform=Mock(), Location=Mock(), Rotation=Mock(),
        AttachmentType=SimpleNamespace(Rigid="rigid"),
    )
    world = Mock()
    world.get_map.return_value.name = "Town05"
    blueprint = world.get_blueprint_library.return_value.find.return_value
    blueprint.has_attribute.return_value = True
    for view in CAMERA_VIEWS:
        blueprint.set_attribute.reset_mock()
        _camera(carla, world, object(), view)
        attributes = dict(call.args for call in blueprint.set_attribute.call_args_list)
        assert attributes["exposure_min_bright"] == attributes["exposure_max_bright"] == "11"
        assert attributes["exposure_compensation"] == "-0.1"
        assert attributes["gamma"] == "2.2"
        assert attributes["bloom_intensity"] == attributes["lens_flare_intensity"] == "0"


def test_payload_marks_ego_from_detector(real_scenario):
    # 4.0.0 (R54): người đi bộ có xe bị đe dọa làm ego (xe thật trong log, không phải AV) => không còn ego minh họa.
    _, sc = real_scenario
    assert sc["ego_is_proxy"] is True and sc["ego_track_id"] == "6096" and "ego_tong_hop" not in sc["tags"]


def test_validate_timeout_returns_reason_not_500(real_scenario, monkeypatch):
    client, sc = real_scenario
    monkeypatch.setattr(main, "ESMINI_BIN", str(FAKE_ESMINI))

    def boom(*a, **k):
        raise subprocess.TimeoutExpired("esmini", 120)
    monkeypatch.setattr(generate, "run_esmini", boom)
    r = client.post(f"/api/v1/scenarios/{sc['id']}/validate", headers=ENGINEER)
    assert r.status_code == 202
    assert r.json()["sim_status"] == "failed" and r.json()["failure_reason"] == generate.ESMINI_TIMEOUT
    assert r.json()["can_submit"] is False


def test_validate_with_corrupt_logical_returns_reason(real_scenario):
    client, sc = real_scenario
    db = SessionLocal()
    xosc = STORAGE_ROOT / db.get(Scenario, sc["id"]).xosc_key
    db.close()
    xosc.with_name("logical.json").write_text("{not json", encoding="utf-8")
    r = client.post(f"/api/v1/scenarios/{sc['id']}/validate", headers=ENGINEER)
    assert r.status_code == 202
    assert r.json()["sim_status"] == "unknown" and r.json()["failure_reason"]


@pytest.mark.parametrize("headers,requester", [(ENGINEER, "demo-engineer"), (REVIEWER, "demo-reviewer")])
def test_both_roles_can_start_and_follow_simulation(real_scenario, monkeypatch, headers, requester):
    client, sc = real_scenario
    with SessionLocal() as db:
        scenario = db.get(Scenario, sc["id"])
        scenario.status = "submitted"
        db.commit()
    monkeypatch.setattr(main, "CARLA_REVIEW_ENABLED", True)
    monkeypatch.setattr("scenariominer.carla_dispatch.fingerprint", lambda _: "test-source")
    monkeypatch.setattr(main.process_review_simulation, "apply_async", lambda **kwargs: None)
    endpoint = f"/api/v1/scenarios/{sc['id']}/review-simulations"
    response = client.post(endpoint, headers=headers, json={"simulator": "carla"})
    assert response.status_code == 202
    job_id = response.json()["id"]
    with SessionLocal() as db:
        assert db.get(ReviewSimulation, job_id).requested_by == requester
    assert client.get(endpoint + "/latest", headers=headers).json()["id"] == job_id
    assert client.get(endpoint + "/" + job_id, headers=headers).status_code == 200
    duplicate = client.post(endpoint, headers=headers, json={"simulator": "carla"})
    assert duplicate.status_code == 202
    assert duplicate.json()["id"] == job_id
    assert client.post(
        f"/api/v1/scenarios/{sc['id']}/review", headers=ENGINEER,
        json={"decision": "approve", "comment": None},
    ).status_code == 403


def test_review_camera_media_supports_three_views_and_legacy_chase(real_scenario):
    client, sc = real_scenario

    def create_job(artifacts):
        job = ReviewSimulation(
            scenario_id=sc["id"], requested_by="demo-reviewer", simulator="carla", status="succeeded",
        )
        db = SessionLocal()
        db.add(job)
        db.commit()
        job_id = job.id
        directory = main.job_directory(job)
        directory.mkdir(parents=True, exist_ok=True)
        for name, payload in artifacts.items():
            (directory / name).write_bytes(payload)
        db.close()
        return job_id

    legacy_id = create_job({"video.mp4": b"legacy chase"})
    legacy_url = f"/api/v1/scenarios/{sc['id']}/review-simulations/{legacy_id}"
    status = client.get(f"{legacy_url}", headers=REVIEWER)
    assert status.json()["available_views"] == ["chase"]
    assert client.get(f"{legacy_url}/video", headers=REVIEWER).content == b"legacy chase"
    missing = client.get(f"{legacy_url}/video?view=driver", headers=REVIEWER)
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "CAMERA_VIEW_NOT_FOUND"

    new_id = create_job({
        "video.mp4": b"chase",
        "video_driver.mp4": b"driver",
        "video_top.mp4": b"top",
        "manifest.json": b'{"views":["chase","driver","top"]}',
    })
    new_url = f"/api/v1/scenarios/{sc['id']}/review-simulations/{new_id}"
    assert client.get(new_url, headers=REVIEWER).json()["available_views"] == ["chase", "driver", "top"]
    assert client.get(f"{new_url}/video?view=driver", headers=ENGINEER).content == b"driver"
    assert client.get(new_url, headers=ENGINEER).json()["available_views"] == ["chase", "driver", "top"]
    assert client.get(f"{new_url}/video?view=driver").status_code == 401
    for view, expected in (("chase", b"chase"), ("driver", b"driver"), ("top", b"top")):
        response = client.get(f"{new_url}/video?view={view}", headers=REVIEWER)
        assert response.status_code == 200 and response.content == expected

    incomplete_id = create_job({
        "video.mp4": b"chase",
        "video_driver.mp4": b"driver",
        "manifest.json": b'{"views":["chase","driver"]}',
    })
    incomplete_url = f"/api/v1/scenarios/{sc['id']}/review-simulations/{incomplete_id}"
    assert client.get(incomplete_url, headers=REVIEWER).json()["available_views"] == []
    missing_media = client.get(f"{incomplete_url}/video?view=chase", headers=REVIEWER)
    assert missing_media.status_code == 404
    assert missing_media.json()["detail"]["code"] == "CAMERA_VIEW_NOT_FOUND"
