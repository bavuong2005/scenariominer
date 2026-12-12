"""Capture failure paths must clean every resource acquired before the failure."""

from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from scenariominer.pipeline_core import carla_review, review_physics
from scenariominer.pipeline_core.carla_review import CarlaReviewError


@pytest.mark.parametrize("log,code", [
    ("Traceback (most recent call last):\nIndexError: deque index out of range", "CARLA_RUNNER_EXCEPTION"),
    ("Watchdog exception - Timeout", "CARLA_RUNNER_WATCHDOG"),
])
def test_capture_detects_runner_failure_without_waiting_for_exit(log, code):
    error = carla_review._capture_log_error(log)
    assert error.code == code
    assert error.infrastructure


def test_normal_runner_output_is_not_failure():
    assert carla_review._capture_log_error("Scenario completed successfully") is None


def test_runner_tail_is_bounded(tmp_path):
    path = tmp_path / "runner.log"
    path.write_bytes(b"x" * 100000 + b"FINAL")
    tail = carla_review._runner_log_tail(path)
    assert len(tail) == 65536
    assert tail.endswith("FINAL")


def test_live_runner_traceback_fails_before_actor_wait(capture, tmp_path):
    (tmp_path / "carla.log").write_text("unused")
    capture.world.get_actors.side_effect = None
    capture.world.get_actors.return_value = []
    # Popen's stream is open already when the log is inspected.
    from unittest.mock import patch

    with patch.object(carla_review, "_runner_log_tail", return_value="Traceback (most recent call last):"):
        with pytest.raises(CarlaReviewError) as error:
            capture.run()
    assert error.value.code == "CARLA_RUNNER_EXCEPTION"
    capture.process.kill.assert_called_once()
    capture.world.apply_settings.assert_called_once()


@pytest.fixture
def capture(monkeypatch, tmp_path):
    ego = SimpleNamespace(id=10, type_id="vehicle.audi.a2", attributes={"role_name": "Ego"})
    actor = SimpleNamespace(id=11, type_id="walker.pedestrian.0001", attributes={"role_name": "Actor"})
    world = Mock(id=42)
    world.get_actors.side_effect = [[], [ego, actor], [ego, actor], [ego, actor]]
    world.get_settings.return_value = "original-settings"
    client = Mock()
    client.get_world.return_value = world
    client.apply_batch_sync.return_value = [SimpleNamespace(error=""), SimpleNamespace(error="")]
    carla = SimpleNamespace(command=SimpleNamespace(DestroyActor=lambda actor_id: actor_id))
    process = Mock()
    process.poll.return_value = None
    monkeypatch.setattr(carla_review.subprocess, "Popen", lambda *_a, **_k: nullcontext(process))
    telemetry = Mock()
    monkeypatch.setattr(review_physics, "Telemetry", lambda *_: telemetry)
    cameras = [Mock() for _ in carla_review.CAMERA_VIEWS]
    for camera in cameras:
        camera.destroy.return_value = True
    factory = Mock(side_effect=cameras)
    monkeypatch.setattr(carla_review, "_camera", factory)

    def run():
        carla_review._capture(carla, client, ["runner"], tmp_path, tmp_path, 2)

    return SimpleNamespace(run=run, cameras=cameras, factory=factory, process=process,
                           telemetry=telemetry, client=client, world=world)


@pytest.mark.parametrize("phase,index", [("create", 0), ("create", 1), ("create", 2),
                                         ("listen", 0), ("listen", 1), ("listen", 2)])
def test_partial_camera_initialization_cleans_all_acquired_sensors(capture, tmp_path, phase, index):
    if phase == "create":
        capture.factory.side_effect = [*capture.cameras[:index], RuntimeError("camera spawn failed")]
        acquired = capture.cameras[:index]
    else:
        capture.cameras[index].listen.side_effect = RuntimeError("camera listen failed")
        acquired = capture.cameras

    with pytest.raises(CarlaReviewError) as error:
        capture.run()

    assert error.value.infrastructure
    assert capture.factory.call_count == (index + 1 if phase == "create" else 3)
    for camera in acquired:
        camera.stop.assert_called_once()
        camera.destroy.assert_called_once()
    capture.telemetry.close.assert_called_once()
    capture.process.kill.assert_called_once()
    capture.process.wait.assert_called_once()
    capture.client.apply_batch_sync.assert_called_once_with([10, 11], False)
    capture.world.apply_settings.assert_called_once_with("original-settings")
    assert not (tmp_path / "recovery_required").exists()
    assert not list(tmp_path.glob("*.mp4"))


@pytest.mark.parametrize("operation", ["close", "write"])
def test_telemetry_failure_does_not_skip_camera_runner_or_world_cleanup(capture, tmp_path, operation):
    capture.cameras[2].listen.side_effect = RuntimeError("camera unavailable")
    getattr(capture.telemetry, operation).side_effect = ValueError("telemetry failed")

    with pytest.raises(CarlaReviewError) as error:
        capture.run()

    assert error.value.infrastructure  # Preserve the camera error, not the telemetry exception.
    for camera in capture.cameras:
        camera.stop.assert_called_once()
        camera.destroy.assert_called_once()
    capture.process.kill.assert_called_once()
    capture.client.apply_batch_sync.assert_called_once_with([10, 11], False)
    capture.world.apply_settings.assert_called_once_with("original-settings")
    assert (tmp_path / "recovery_required").exists() == (operation == "close")


@pytest.mark.parametrize("operation", ["stop", "destroy", "destroy_false"])
def test_one_camera_cleanup_failure_does_not_skip_other_resources(capture, tmp_path, operation):
    capture.cameras[2].listen.side_effect = RuntimeError("listen failed")
    if operation == "destroy_false":
        capture.cameras[0].destroy.return_value = False
    else:
        getattr(capture.cameras[0], operation).side_effect = RuntimeError("sensor cleanup failed")

    with pytest.raises(CarlaReviewError):
        capture.run()

    for camera in capture.cameras:
        camera.stop.assert_called_once()
        camera.destroy.assert_called_once()
    capture.telemetry.close.assert_called_once()
    capture.process.kill.assert_called_once()
    capture.world.apply_settings.assert_called_once_with("original-settings")
    assert (tmp_path / "recovery_required").exists()
