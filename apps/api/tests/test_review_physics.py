import json
from unittest.mock import Mock

import pytest
from scenariominer.pipeline_core import review_physics


def fixture_case(tmp_path, monkeypatch):
    source = tmp_path / "scenario.xosc"
    source.write_text("source-v1")
    entity = {"t": [i * .05 for i in range(41)], "x": [i * .5 for i in range(41)],
              "y": [0.] * 41, "speed": [10.] * 41, "h": [0.] * 41}
    actor = {**entity, "y": [20.] * 41}
    trajectory = {"entities": {"Ego": entity, "Actor": actor}, "dt": .05,
                  "init_velocity": {"Ego": 10., "Actor": 10.}}
    (tmp_path / "trajectory.json").write_text(json.dumps(trajectory))
    (tmp_path / "telemetry.json").write_text('{"error":false}')
    monkeypatch.setattr(review_physics, "carla_csv_to_trajectory", lambda _: trajectory)
    return source, trajectory


def test_missing_evidence_is_not_passed(tmp_path):
    source = tmp_path / "scenario.xosc"
    source.write_text("test")
    assert review_physics.evaluate(tmp_path, source)["status"] == "inconclusive"


def test_complete_aligned_evidence_has_comparison(tmp_path, monkeypatch):
    source, _ = fixture_case(tmp_path, monkeypatch)
    result = review_physics.evaluate(tmp_path, source)
    assert result["status"] == "passed"
    assert result["comparison"]["Ego"]["speed_rms"] == 0
    assert result["reference_sha256"]
    assert result["video_time_offset"] is None


def test_missing_initialization_is_inconclusive(tmp_path, monkeypatch):
    source, trajectory = fixture_case(tmp_path, monkeypatch)
    trajectory["init_velocity"] = {}
    result = review_physics.evaluate(tmp_path, source)
    assert result["status"] == "inconclusive"
    assert result["reason_code"] == "INITIAL_VELOCITY_NOT_OBSERVED"


def test_partial_actor_coverage_is_inconclusive(tmp_path, monkeypatch):
    source, trajectory = fixture_case(tmp_path, monkeypatch)
    trajectory["entities"]["Actor"]["t"] = [i * .05 for i in range(10)]
    assert review_physics.evaluate(tmp_path, source)["status"] == "inconclusive"


def test_unreliable_recorder_is_inconclusive(tmp_path, monkeypatch):
    source, _ = fixture_case(tmp_path, monkeypatch)
    (tmp_path / "telemetry.json").write_text('{"error":true}')
    assert review_physics.evaluate(tmp_path, source)["status"] == "inconclusive"


@pytest.mark.parametrize("failure", ["stop", "destroy", "destroy_false", "callback"])
def test_telemetry_cleanup_attempts_every_resource(failure):
    recorder = review_physics.Telemetry.__new__(review_physics.Telemetry)
    recorder.world = Mock()
    recorder.callback = 17
    recorder.error, recorder.errors = False, []
    sensors = [Mock(), Mock()]
    for sensor in sensors:
        sensor.destroy.return_value = True
    recorder.sensors = sensors.copy()
    if failure == "callback":
        recorder.world.remove_on_tick.side_effect = RuntimeError("disconnected")
    elif failure == "destroy_false":
        sensors[0].destroy.return_value = False
    else:
        getattr(sensors[0], failure).side_effect = RuntimeError("disconnected")
    with pytest.raises(RuntimeError, match="cleanup"):
        recorder.close()
    for sensor in sensors:
        sensor.stop.assert_called_once()
        sensor.destroy.assert_called_once()
    assert recorder.error
    assert recorder.errors == ["RECORDER_CLEANUP_FAILED"]
