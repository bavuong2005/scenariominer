"""A failed spawn must not turn a hung ScenarioRunner into a service outage."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from scenariominer import town05_admission
from scenariominer.pipeline_core import carla_review
from scenariominer.pipeline_core.carla_review import CarlaReviewError


@pytest.fixture
def preflight(monkeypatch, tmp_path):
    def actor(actor_id, role):
        return SimpleNamespace(id=actor_id, type_id="vehicle.audi.a2", attributes={"role_name": role})

    original = actor(10, "Ego")
    spawned = [actor(11, "Ego"), actor(12, "Actor"), actor(13, "Bg1"), actor(14, "traffic")]
    world = Mock()
    world.get_settings.return_value = "original-settings"
    world.get_actors.side_effect = [[original], [original, *spawned], [original, *spawned]]
    client = Mock()
    client.get_world.return_value = world
    client.apply_batch_sync.return_value = [SimpleNamespace(error="") for _ in range(3)]
    carla = SimpleNamespace(command=SimpleNamespace(DestroyActor=lambda actor_id: actor_id))
    monkeypatch.setattr(carla_review, "_prepare_carla_scenario",
                        lambda *_: (carla, client, ["runner"], tmp_path, "0.9.16"))
    state = SimpleNamespace(log="", exited=False, killed=False)
    process = Mock()
    process.poll.side_effect = lambda: 0 if state.exited else (-9 if state.killed else None)
    process.kill.side_effect = lambda: setattr(state, "killed", True)
    process.wait.return_value = -9

    def popen(*_args, stdout, **_kwargs):
        stdout.write(state.log.encode())
        stdout.flush()
        process.returncode = 0 if state.exited else None
        return process

    monkeypatch.setattr(carla_review.subprocess, "Popen", popen)
    # Advancing directly to the deadline keeps a broken implementation from
    # making the test itself hang for the real 110-second watchdog deadline.
    clock = SimpleNamespace(monotonic=Mock(side_effect=[0.0, 111.0, 111.0]), sleep=Mock())
    monkeypatch.setattr(carla_review, "time", clock)

    def run():
        return carla_review.preflight_carla(tmp_path / "input.xosc", tmp_path / "road.xodr", 2, tmp_path)

    return SimpleNamespace(run=run, state=state, process=process, client=client, world=world, clock=clock)


@pytest.mark.parametrize("exited", [False, True])
def test_partial_spawn_is_rejected_before_the_watchdog_timeout(preflight, exited):
    preflight.state.exited = exited
    preflight.state.log = ("WARNING: Not all actors were spawned\n"
                           "AttributeError: 'NoneType' object has no attribute 'id'\n")

    with pytest.raises(CarlaReviewError) as error:
        preflight.run()

    assert error.value.code == "TOWN05_ACTOR_INIT_FAILED"
    assert not error.value.infrastructure
    preflight.clock.sleep.assert_not_called()
    if not exited:
        assert preflight.clock.monotonic.call_count == 1
        preflight.process.kill.assert_called_once()
        preflight.process.wait.assert_called_once()
    preflight.client.apply_batch_sync.assert_called_once_with([11, 12, 13], False)
    preflight.world.apply_settings.assert_called_once_with("original-settings")


def test_successful_preflight_cleans_background_but_preserves_other_actors(preflight):
    preflight.state.exited = True
    assert preflight.run()["status"] == "passed"
    preflight.client.apply_batch_sync.assert_called_once_with([11, 12, 13], False)
    preflight.process.kill.assert_not_called()


def test_connection_failure_is_not_downgraded_by_a_spawn_warning(preflight):
    preflight.state.log = "Not all actors were spawned\nConnection reset by peer\n"
    with pytest.raises(CarlaReviewError) as error:
        preflight.run()
    assert error.value.infrastructure
    preflight.process.kill.assert_called_once()


@pytest.mark.parametrize("log", ["", "AttributeError: 'NoneType' object has no attribute 'id'\n"])
def test_unexplained_timeout_still_fails_as_infrastructure(preflight, log):
    preflight.state.log = log
    with pytest.raises(CarlaReviewError, match="thời gian cho phép") as error:
        preflight.run()
    assert error.value.infrastructure
    preflight.process.kill.assert_called_once()
    preflight.client.apply_batch_sync.assert_called_once_with([11, 12, 13], False)


def test_spawn_failure_with_failed_cleanup_requires_recovery(preflight, tmp_path):
    preflight.state.log = "Not all actors were spawned\n"
    preflight.client.apply_batch_sync.return_value = [SimpleNamespace(error="destroy failed")]
    with pytest.raises(CarlaReviewError, match="cleanup") as error:
        preflight.run()
    assert error.value.infrastructure
    assert (tmp_path / "recovery_required").is_file()


def test_admission_recognizes_partial_spawn_evidence(tmp_path):
    (tmp_path / "carla.log").write_text("WARNING: Not all actors were spawned\n", encoding="utf-8")
    assert town05_admission._reason(CarlaReviewError("runner stopped"), tmp_path) == "TOWN05_ACTOR_INIT_FAILED"
