"""Kiểm tra vật lý sau mô phỏng (R14a): luật cố định trên quỹ đạo dạng trajectory.json."""
import csv
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient
from scenariominer import main, worker
from scenariominer.db import SessionLocal
from scenariominer.models import Scenario
from scenariominer.pipeline_core.physics_check import (
    PHYSICS_LIMITS,
    carla_csv_to_trajectory,
    check_carla,
    check_trajectory,
    tracking_errors,
)
from test_worker_api import _new_run, no_esmini, schema  # noqa: F401  (fixture dùng chung)

DT = 0.05


def entity(speed, x0=100.0, y=None, h=None, dt=DT):
    """Dựng entity từ dãy tốc độ (tích phân vị trí dọc trục x)."""
    v = np.asarray(speed, float)
    t = np.arange(len(v)) * dt
    x = x0 + np.concatenate([[0.0], np.cumsum((v[:-1] + v[1:]) / 2 * dt)])
    y = np.full(len(v), -1.75) if y is None else np.asarray(y, float)
    h = np.zeros(len(v)) if h is None else np.asarray(h, float)
    return {"t": t.round(3).tolist(), "x": x.tolist(), "y": y.tolist(), "h": h.tolist(), "speed": v.tolist()}


def traj(ego, actor, kind="car"):
    return {"dt": DT, "duration": ego["t"][-1], "actor_kind": kind, "entities": {"Ego": ego, "Actor": actor}}


def codes(result):
    return {(v["code"], v["actor"]) for v in result["violations"]}


def test_no_trajectory_is_unknown():
    assert check_trajectory(None)["status"] == "unknown"
    assert check_trajectory({"entities": {}})["status"] == "unknown"


def test_missing_actor_is_unknown_not_passed():
    r = check_trajectory({"dt": DT, "entities": {"Ego": entity([10.0] * 100)}})
    assert r["status"] == "unknown" and r["violations"] == []
    assert {(u["actor"], u["check"]) for u in r["unchecked"]} == {("Actor", "all"), ("Ego+Actor", "collision")}


def test_too_few_samples_is_unknown_not_passed():
    r = check_trajectory(traj(entity([10.0] * 100), entity([10.0] * 3, x0=150.0)))   # cửa sổ làm mượt cần > 3 mẫu
    assert r["status"] == "unknown"
    assert ("Actor", "kinematics") in {(u["actor"], u["check"]) for u in r["unchecked"]}


def test_missing_speed_is_unknown_not_passed():
    actor = entity([10.0] * 100, x0=150.0)
    del actor["speed"]
    r = check_trajectory(traj(entity([10.0] * 100), actor))
    assert r["status"] == "unknown"
    assert ("Actor", "jump") in {(u["actor"], u["check"]) for u in r["unchecked"]}


def test_violation_with_incomplete_data_is_still_warning():
    v = [10.0] * 20 + [20.0] * 80          # bước nhảy tốc độ ở Ego, Actor thiếu hẳn
    r = check_trajectory({"dt": DT, "entities": {"Ego": entity(v)}})
    assert r["status"] == "warning" and ("SPEED_JUMP", "Ego") in codes(r)
    assert r["unchecked"]


def test_constant_speed_far_apart_passes():
    r = check_trajectory(traj(entity([10.0] * 100), entity([10.0] * 100, x0=150.0)))
    assert r["status"] == "passed" and r["violations"] == [] and r["unchecked"] == []
    assert r["version"] == PHYSICS_LIMITS["version"]
    assert r["metrics"]["Ego"]["max_speed"] == 10.0
    assert abs(r["metrics"]["Ego"]["max_decel"]) < 0.05


def test_piecewise_linear_braking_within_limits_passes():
    # esmini dựng tốc độ tuyến tính từng đoạn: gia tốc đổi bậc ở mốc nối, jerk thô rất lớn nhưng không phải lỗi.
    v = np.concatenate([np.full(40, 12.0), np.linspace(12.0, 3.0, 61), np.full(40, 3.0)])   # -3 m/s² trong 3 s
    r = check_trajectory(traj(entity([8.0] * len(v)), entity(v, x0=160.0)))
    assert r["status"] == "passed", r["violations"]
    assert 2.5 < r["metrics"]["Actor"]["max_decel"] < 3.3


def test_noisy_speed_reading_does_not_create_jerk():
    # Tốc độ đọc được nhiễu ±0,2 m/s mỗi tick (như get_velocity() của CARLA) nhưng vị trí mượt.
    clean = np.linspace(10.0, 8.0, 120)
    e = entity(clean, x0=150.0)
    e["speed"] = (clean + 0.2 * (-1) ** np.arange(len(clean))).tolist()
    raw_jerk = np.abs(np.diff(np.diff(e["speed"]) / DT) / DT).max()
    assert raw_jerk > 100                                  # đạo hàm thô: jerk giả
    r = check_trajectory(traj(entity([8.0] * 120), e))
    assert ("JERK_EXCEEDED", "Actor") not in codes(r)
    assert r["metrics"]["Actor"]["max_jerk"] < 5


def test_speed_jump_flagged_once_with_time():
    v = [0.0] * 20 + [10.0] * 60                           # 0 → 10 m/s trong một tick (đặt thẳng tốc độ)
    r = check_trajectory(traj(entity([5.0] * 80, x0=0.0), entity(v, x0=200.0)))
    jump = next(x for x in r["violations"] if x["code"] == "SPEED_JUMP")
    assert jump["actor"] == "Actor" and jump["t"] == 1.0 and jump["count"] == 1
    assert jump["value"] == pytest.approx(200.0) and jump["limit"] == 15.0


def test_teleport_flagged_as_position_jump():
    e = entity([10.0] * 60, x0=150.0)
    e["x"] = [x + (20.0 if i >= 30 else 0.0) for i, x in enumerate(e["x"])]
    assert ("POSITION_JUMP", "Actor") in codes(check_trajectory(traj(entity([8.0] * 60), e)))


def test_hard_deceleration_beyond_limit():
    v = np.concatenate([np.full(30, 20.0), np.linspace(20.0, 0.0, 21), np.zeros(30)])   # -20 m/s²
    r = check_trajectory(traj(entity([5.0] * len(v), x0=0.0), entity(v, x0=300.0)))
    assert {("DECEL_EXCEEDED", "Actor"), ("FRICTION_EXCEEDED", "Actor")} <= codes(r)
    decel = next(x for x in r["violations"] if x["code"] == "DECEL_EXCEEDED")
    assert decel["value"] < -8.0 and decel["limit"] == -8.0 and decel["unit"] == "m/s²"


def test_aggressive_lane_change_exceeds_friction_circle():
    n = 80
    tt = np.arange(n) * DT
    lc = np.clip((tt - 1.0) / 0.6, 0, 1)                   # đổi làn 3,5 m trong 0,6 s
    y = -1.75 + 3.5 * (1 - np.cos(np.pi * lc)) / 2         # a_lat đỉnh = π²·3,5 / (2·0,6²) ≈ 48 m/s²
    actor = entity([15.0] * n, x0=150.0, y=y)
    r = check_trajectory(traj(entity([15.0] * n, x0=0.0), actor))
    assert ("FRICTION_EXCEEDED", "Actor") in codes(r)
    assert r["metrics"]["Actor"]["max_lat_accel"] > 20


def test_gentle_lane_change_passes():
    n = 120
    tt = np.arange(n) * DT
    lc = np.clip((tt - 1.0) / 3.0, 0, 1)                   # 3 s → a_lat đỉnh ≈ 1,9 m/s²
    y = -1.75 + 3.5 * (1 - np.cos(np.pi * lc)) / 2
    r = check_trajectory(traj(entity([15.0] * n, x0=0.0), entity([15.0] * n, x0=150.0, y=y)))
    assert r["status"] == "passed", r["violations"]


def test_rear_end_collision_and_initial_overlap():
    ego = entity([15.0] * 100, x0=100.0)
    lead = entity([5.0] * 100, x0=120.0)                   # khoảng cách 20 m, tiếp cận 10 m/s
    hit = next(x for x in check_trajectory(traj(ego, lead))["violations"] if x["code"] == "COLLISION")
    assert hit["actor"] == "Ego+Actor" and 1.4 < hit["t"] < 1.7
    overlap = check_trajectory(traj(entity([5.0] * 40), entity([5.0] * 40, x0=102.0)))
    assert overlap["violations"][0]["code"] == "INIT_OVERLAP" and overlap["violations"][0]["t"] == 0.0


def test_side_by_side_in_adjacent_lanes_is_not_collision():
    r = check_trajectory(traj(entity([10.0] * 60), entity([10.0] * 60, y=[1.75] * 60)))
    assert ("COLLISION", "Ego+Actor") not in codes(r) and ("INIT_OVERLAP", "Ego+Actor") not in codes(r)


def test_pedestrian_limits_and_no_vehicle_checks():
    n = 80
    ped = {"t": (np.arange(n) * DT).round(3).tolist(), "x": [130.0] * n,
           "y": (5.0 - 4.0 * np.arange(n) * DT).tolist(), "h": [-np.pi / 2] * n, "speed": [4.0] * n}
    r = check_trajectory(traj(entity([8.0] * n, x0=0.0), ped, kind="pedestrian"))
    assert ("PED_SPEED_EXCEEDED", "Actor") in codes(r)
    assert "max_friction_ratio" not in r["metrics"]["Actor"]


def test_pedestrian_step_start_is_reported():
    # Người đi bộ đổi 0 → 1,4 m/s trong một tick (generator trước R41 làm vậy với AbsoluteSpeedAction step).
    n = 80
    v = np.array([0.0] * 40 + [1.4] * 40)
    y = 5.0 - np.concatenate([[0.0], np.cumsum(v[1:] * DT)])
    ped = {"t": (np.arange(n) * DT).round(3).tolist(), "x": [130.0] * n, "y": y.tolist(),
           "h": [-np.pi / 2] * n, "speed": v.tolist()}
    assert ("SPEED_JUMP", "Actor") in codes(check_trajectory(traj(entity([8.0] * n, x0=0.0), ped, kind="pedestrian")))


def _write_carla_csv(path, rows):
    fields = ["frame", "sim_time", "role", "type_id", "throttle", "brake", "steer", "x", "y", "yaw_deg", "speed",
              "collision_with"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def _carla_rows(speeds, roles=("Ego", "Actor"), x0=None, collide=None, type_id="vehicle.audi.a2"):
    """Dòng CSV control_logger; `speeds[role]` là hàm i → tốc độ. Mỗi 7 tick logger ghi trùng một dòng."""
    rows, x = [], dict(x0 or {"Ego": 100.0, "Actor": 130.0})
    for i in range(60):
        frame, t = 1000 + i, 3.0 + i * DT
        for role in roles:
            v = speeds[role](i)
            x[role] += v * DT
            row = dict(frame=frame, sim_time=round(t, 4), role=role, type_id=type_id,
                       throttle=0.75 if v else 0.0, brake=0.0, steer=0.0, x=x[role], y=-1.75, yaw_deg=0.0, speed=v,
                       collision_with="")
            if i % 7 == 0:                                 # logger gắn hai lần → dòng trùng
                first = dict(row, collision_with=collide if (i, role) == (28, "Ego") else "")
                rows += [first, row]                       # va chạm chỉ nằm ở bản trùng đầu tiên
            else:
                rows.append(row)
    return rows


def test_carla_csv_starts_at_init_velocity_tick(tmp_path):
    # Tick 5: ScenarioRunner đặt vận tốc khởi tạo 0 → 10 m/s (xe spawn đứng yên). Đó là t = 0 của esmini.
    speed = lambda i: 0.0 if i < 5 else 10.0             # noqa: E731
    path = tmp_path / "control_log.csv"
    _write_carla_csv(path, _carla_rows({"Ego": speed, "Actor": speed}, collide="walker.pedestrian.0001"))
    tr = carla_csv_to_trajectory(path)
    ego = tr["entities"]["Ego"]
    assert tr["dt"] == DT and ego["t"][0] == 0.0 and len(ego["t"]) == len(set(ego["t"])) == 55
    assert ego["speed"][:2] == [10.0, 10.0]
    assert tr["init_velocity"] == {"Ego": 10.0, "Actor": 10.0}
    assert [c for c in ego["collision_with"] if c] == ["walker.pedestrian.0001"]   # dedup không làm mất va chạm
    result = check_carla(tr)
    assert "SPEED_JUMP" not in {code for code, _ in codes(result)}
    assert ("COLLISION_SENSOR", "Ego") in codes(result) and result["status"] == "warning"
    assert result["metrics"]["Ego"]["init_velocity_set"] is True and result["metrics"]["Actor"]["init_speed"] == 10.0
    assert result["metrics"]["Ego"]["max_brake_cmd"] == 0.0
    ref = {"entities": {"Ego": entity([10.0] * 60), "Actor": entity([12.0] * 60, x0=130.0)}}
    errs = {v["actor"]: v for v in tracking_errors(tr, ref)}
    # Cùng mốc 0 với esmini: Ego khớp, Actor chậm hơn 2 m/s mọi tick.
    assert set(errs) == {"Actor"}
    assert errs["Actor"]["value"] == pytest.approx(-2.0) and errs["Actor"]["count"] == 55


def test_carla_csv_staggered_init_velocity(tmp_path):
    # ScenarioRunner đặt vận tốc cho Actor ở tick 5, Ego ở tick 6: cả hai là khởi tạo, mốc 0 là tick 6.
    path = tmp_path / "control_log.csv"
    _write_carla_csv(path, _carla_rows({"Ego": lambda i: 0.0 if i < 6 else 10.0,
                                        "Actor": lambda i: 0.0 if i < 5 else 12.0}))
    tr = carla_csv_to_trajectory(path)
    assert tr["init_velocity"] == {"Ego": 10.0, "Actor": 12.0}
    assert tr["entities"]["Ego"]["speed"][0] == 10.0 and len(tr["entities"]["Ego"]["t"]) == 54
    assert "SPEED_JUMP" not in {code for code, _ in codes(check_carla(tr))}


def test_carla_csv_mid_scenario_jump_still_flagged(tmp_path):
    # Sau khởi tạo, tốc độ tụt 10 → 2 m/s trong một tick (vd. set_target_velocity giữa kịch bản): vẫn là SPEED_JUMP.
    path = tmp_path / "control_log.csv"
    _write_carla_csv(path, _carla_rows({"Ego": lambda i: 0.0 if i < 5 else 10.0,
                                        "Actor": lambda i: 0.0 if i < 5 else (10.0 if i < 30 else 2.0)}))
    result = check_carla(carla_csv_to_trajectory(path))
    jump = next(v for v in result["violations"] if v["code"] == "SPEED_JUMP")
    assert jump["actor"] == "Actor" and jump["t"] == pytest.approx(25 * DT) and jump["count"] == 1


def test_carla_walker_starting_later_is_not_init_velocity(tmp_path):
    # Người đi bộ đứng yên lúc xe được đặt vận tốc, tự bước đi sau đó: không phải vận tốc khởi tạo.
    path = tmp_path / "control_log.csv"
    rows = _carla_rows({"Ego": lambda i: 0.0 if i < 5 else 10.0}, roles=("Ego",))
    walk = _carla_rows({"Actor": lambda i: 0.0 if i < 20 else 1.4}, roles=("Actor",), type_id="walker.pedestrian.0001",
                       x0={"Actor": 140.0})
    _write_carla_csv(path, rows + [dict(r, brake="") for r in walk])
    tr = carla_csv_to_trajectory(path)
    assert tr["actor_kind"] == "pedestrian" and tr["init_velocity"] == {"Ego": 10.0}
    assert ("SPEED_JUMP", "Actor") in codes(check_carla(tr))   # 0 → 1,4 m/s trong một tick giữa kịch bản


# ---------------------------------------------------------------- API (R14a)

PHYS_WARN = {"version": "1.0.0", "status": "warning", "metrics": {},
             "violations": [{"code": "COLLISION", "actor": "Ego+Actor", "value": None, "limit": None,
                             "unit": None, "t": 1.5, "count": 3}]}
ENGINEER = {"Authorization": "Bearer demo-engineer"}


def _real_scenario():
    run_id = _new_run(is_mock=False, event_types=("hard_braking",))
    worker.process_run(run_id)
    db = SessionLocal()
    s = db.query(Scenario).filter_by(run_id=run_id).one()
    db.close()
    return s


@pytest.mark.usefixtures("no_esmini")
def test_validate_stores_physics_and_warning_does_not_block_submit(monkeypatch):
    from scenariominer.pipeline_core.generate import SimulationOutcome
    s = _real_scenario()
    client = TestClient(main.app)
    assert client.get(f"/api/v1/runs/{s.run_id}/events", headers=ENGINEER).status_code == 200
    monkeypatch.setattr(main, "revalidate", lambda *a: SimulationOutcome(
        xml_status="valid", sim_status="passed", trajectory={"entities": {}}, physics=PHYS_WARN))
    body = client.post(f"/api/v1/scenarios/{s.id}/validate", headers=ENGINEER).json()
    assert body["physics_status"] == "warning" and body["physics_checks"] == PHYS_WARN
    assert body["can_submit"] is True
    assert client.post(f"/api/v1/scenarios/{s.id}/submit", headers=ENGINEER).status_code == 200


@pytest.mark.usefixtures("no_esmini")
def test_patch_range_resets_physics(monkeypatch):
    from scenariominer.pipeline_core.generate import SimulationOutcome
    s = _real_scenario()
    client = TestClient(main.app)
    monkeypatch.setattr(main, "revalidate", lambda *a: SimulationOutcome(
        xml_status="valid", sim_status="passed", trajectory={"entities": {}}, physics=PHYS_WARN))
    params = client.post(f"/api/v1/scenarios/{s.id}/validate", headers=ENGINEER).json()["parameters"]
    p = params[0]
    body = client.patch(f"/api/v1/scenarios/{s.id}", headers=ENGINEER, json={"parameters": [
        {"key": p["key"], "range_min": p["range_min"], "range_max": p["range_max"] + 1}]}).json()
    assert body["physics_status"] == "unknown" and body["physics_checks"] is None


def test_physics_result_is_json_serializable():
    r = check_trajectory(traj(entity([15.0] * 100), entity([5.0] * 100, x0=120.0)))
    assert json.loads(json.dumps(r, allow_nan=False)) == r
