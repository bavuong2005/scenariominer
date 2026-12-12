"""R63: sửa theo phản hồi người dùng (gửi lại, PATCH trường lạ, báo cáo Run, khoảng khi log bằng 0)."""
import pytest
from fastapi.testclient import TestClient
from scenariominer import main, worker
from scenariominer.db import SessionLocal
from scenariominer.models import Scenario
from scenariominer.pipeline_core.generate import SimulationOutcome
from scenariominer.pipeline_core.parameters import suggested_range
from test_worker_api import _new_run, no_esmini, schema  # noqa: F401  (fixture dùng chung)

ENGINEER = {"Authorization": "Bearer demo-engineer"}


def _real_scenario():
    run_id = _new_run(is_mock=False, event_types=("hard_braking",))
    worker.process_run(run_id)
    db = SessionLocal()
    s = db.query(Scenario).filter_by(run_id=run_id).one()
    db.close()
    return s


def _set(scenario_id, **fields):
    db = SessionLocal()
    s = db.get(Scenario, scenario_id)
    for key, value in fields.items():
        setattr(s, key, value)
    db.commit()
    db.close()


def test_zero_observed_gets_absolute_window():
    assert suggested_range(0.0, unit="s") == (0.0, 1.0)
    assert suggested_range(0.0, unit="m") == (0.0, 2.0)
    assert suggested_range(0.0, unit="m/s") == (0.0, 1.0)
    assert suggested_range(0.0) == (0.0, 0.0)          # đơn vị lạ: giữ cách cũ
    assert suggested_range(10.0, unit="m") == (8.0, 12.0)


@pytest.mark.usefixtures("no_esmini")
def test_submit_error_codes_and_resubmit_after_changes_requested(monkeypatch):
    s = _real_scenario()
    client = TestClient(main.app)
    monkeypatch.setattr(main, "revalidate", lambda *a: SimulationOutcome(
        xml_status="valid", sim_status="passed", trajectory={"entities": {}}))

    _set(s.id, xml_status="invalid", sim_status="failed", sim_dirty=False)
    assert client.post(f"/api/v1/scenarios/{s.id}/submit", headers=ENGINEER).json()["detail"]["code"] == "XML_INVALID"
    _set(s.id, xml_status="valid", sim_status="passed", sim_dirty=True)
    assert client.post(f"/api/v1/scenarios/{s.id}/submit", headers=ENGINEER).json()["detail"]["code"] == "SIM_STALE"
    _set(s.id, sim_status="failed", sim_dirty=False)
    assert client.post(f"/api/v1/scenarios/{s.id}/submit", headers=ENGINEER).json()["detail"]["code"] == "SIM_NOT_PASSED"

    # Reviewer yêu cầu sửa; kết quả chạy thử vẫn còn hiệu lực => gửi lại được, không báo SIM_NOT_PASSED.
    _set(s.id, sim_status="passed", status="changes_requested")
    row = next(r for r in client.get(f"/api/v1/runs/{s.run_id}/events", headers=ENGINEER).json() if r["scenario"]["id"] == s.id)
    assert row["scenario"]["can_submit"] is True and row["scenario"]["clip_start"] >= 0
    r = client.post(f"/api/v1/scenarios/{s.id}/submit", headers=ENGINEER)
    assert r.status_code == 200 and r.json()["status"] == "submitted"
    r = client.post(f"/api/v1/scenarios/{s.id}/submit", headers=ENGINEER)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "INVALID_STATE"


@pytest.mark.usefixtures("no_esmini")
def test_patch_rejects_unknown_fields():
    s = _real_scenario()
    client = TestClient(main.app)
    key = s.parameters[0]["key"]
    r = client.patch(f"/api/v1/scenarios/{s.id}", headers=ENGINEER, json={"parameter_values": {key: 1.0}})
    assert r.status_code == 422


@pytest.mark.usefixtures("no_esmini")
def test_report_has_simulation_numbers_without_labels():
    s = _real_scenario()
    _set(s.id, sim_status="passed", rmse_longitudinal=0.2, rmse_lateral=0.4)
    client = TestClient(main.app)
    report = client.get(f"/api/v1/runs/{s.run_id}/report", headers=ENGINEER).json()
    assert report["reason"] == "NO_LABELS" and report["metrics"] is None
    summary = report["summary"]
    assert summary["simulation_pass_rate"] == 1.0
    assert summary["rmse_longitudinal"] == 0.2 and summary["rmse_lateral"] == 0.4
