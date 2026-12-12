"""A transient read failure must not discard an otherwise healthy pipeline run."""

import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from scenariominer.pipeline_core import carla_review
from scenariominer.pipeline_core.carla_review import CarlaReviewError


def rpc_events(directory):
    return json.loads((directory / "carla_rpc.json").read_text(encoding="utf-8"))["events"]


@pytest.fixture
def prepared(monkeypatch, tmp_path):
    runner = tmp_path / "runner"
    runner.mkdir()
    (runner / "scenario_runner.py").touch()
    xosc = tmp_path / "source.xosc"
    xosc.write_text("<OpenSCENARIO />", encoding="utf-8")
    world = Mock(id=42)
    world.get_settings.return_value = SimpleNamespace(no_rendering_mode=False)
    world.get_actors.return_value = []
    world.get_map.return_value.name = "Carla/Maps/" + carla_review.TOWN
    client = Mock()
    client.get_world.return_value = world
    client.get_server_version.return_value = "0.9.16"
    module = SimpleNamespace(Client=Mock(return_value=client))
    monkeypatch.setitem(sys.modules, "carla", module)
    monkeypatch.setitem(sys.modules, "xmlschema", SimpleNamespace(XMLSchema=Mock(), XMLSchemaException=ValueError))
    monkeypatch.setenv("SCENARIO_RUNNER_ROOT", str(runner))
    monkeypatch.setenv("CARLA_HOST", "configured-server")
    monkeypatch.setenv("CARLA_PORT", "2000")
    compile_xosc = Mock(return_value=b"<OpenSCENARIO />")
    monkeypatch.setattr(carla_review, "compile_carla_xosc", compile_xosc)
    monkeypatch.setattr(carla_review, "write_controller", Mock())
    sleep = Mock()
    monkeypatch.setattr(carla_review.time, "sleep", sleep)
    process = Mock(returncode=0)
    process.poll.return_value = 0
    popen = Mock(return_value=process)
    monkeypatch.setattr(carla_review.subprocess, "Popen", popen)
    return SimpleNamespace(client=client, world=world, module=module, compile=compile_xosc,
                           sleep=sleep, process=process, popen=popen, xosc=xosc, directory=tmp_path)


def test_healthy_preflight_has_no_retry_delay_or_diagnostic_file(prepared):
    p = prepared
    result = carla_review.preflight_carla(p.xosc, p.xosc, 2, p.directory)
    assert result["status"] == "passed"
    p.sleep.assert_not_called()
    p.popen.assert_called_once()
    p.compile.assert_called_once()
    assert not (p.directory / "carla_rpc.json").exists()


@pytest.mark.parametrize("failure", [
    "time-out of 8000ms while waiting for the simulator at private-server:2000",
    "Connection reset by peer", "rpc::rpc_error during read",
])
def test_initial_connection_read_recovers_without_replaying_runner(prepared, failure):
    p = prepared
    p.client.get_server_version.side_effect = [RuntimeError(failure), "0.9.16"]
    result = carla_review.preflight_carla(p.xosc, p.xosc, 2, p.directory)
    assert result["status"] == "passed"
    assert p.sleep.call_args_list == [call(0.5)]
    p.popen.assert_called_once()
    p.compile.assert_called_once()
    p.world.apply_settings.assert_called_once()
    events = rpc_events(p.directory)
    assert [(e["operation"], e["attempt"], e["status"]) for e in events] == [
        ("connect.version", 1, "retrying"), ("connect.version", 2, "recovered"),
    ]
    assert "private-server" not in (p.directory / "carla_rpc.json").read_text()


@pytest.mark.parametrize("operation", ["world", "settings", "actors"])
def test_snapshot_transport_failure_is_retried_before_starting_runner(prepared, operation, monkeypatch):
    p = prepared
    # The prepare phase is independently tested above. This isolates the second
    # snapshot where RUN-E4996EEA failed after compilation but before Popen.
    original = carla_review._prepare_carla_scenario

    def prepare(*args, **kwargs):
        result = original(*args, **kwargs)
        target = getattr(p.client if operation == "world" else p.world, "get_" + operation)
        value = p.world if operation == "world" else (
            p.world.get_settings.return_value if operation == "settings" else [])
        # Cleanup must still have a usable world after consuming the failures.
        target.side_effect = iter([RuntimeError("time-out of 8000ms"), RuntimeError("Connection reset"),
                                   value, value, value, value])
        return result

    monkeypatch.setattr(carla_review, "_prepare_carla_scenario", prepare)
    p.sleep.side_effect = lambda _: p.popen.assert_not_called()
    assert carla_review.preflight_carla(p.xosc, p.xosc, 2, p.directory)["status"] == "passed"
    assert p.sleep.call_args_list == [call(0.5), call(1.0)]
    p.popen.assert_called_once()
    assert [e["status"] for e in rpc_events(p.directory)] == ["retrying", "retrying", "recovered"]
    assert all(e["operation"] == "preflight." + operation for e in rpc_events(p.directory))


def test_persistent_connection_error_stops_before_runner_and_is_recorded(prepared):
    p = prepared
    p.client.get_server_version.side_effect = RuntimeError("time-out of 8000ms")
    with pytest.raises(CarlaReviewError, match="không kết nối") as error:
        carla_review.preflight_carla(p.xosc, p.xosc, 2, p.directory)
    assert error.value.infrastructure
    assert p.client.get_server_version.call_count == 3
    assert p.sleep.call_args_list == [call(0.5), call(1.0)]
    p.popen.assert_not_called()
    p.compile.assert_not_called()
    p.world.apply_settings.assert_not_called()
    assert [e["status"] for e in rpc_events(p.directory)] == ["retrying", "retrying", "exhausted"]


def test_wrong_version_does_not_retry_or_access_world(prepared):
    p = prepared
    p.client.get_server_version.return_value = "0.9.15"
    with pytest.raises(CarlaReviewError, match="0.9.16"):
        carla_review.preflight_carla(p.xosc, p.xosc, 2, p.directory)
    p.sleep.assert_not_called()
    p.client.get_server_version.assert_called_once()
    p.client.get_world.assert_not_called()
    p.popen.assert_not_called()


def test_non_transport_error_is_not_retried(prepared):
    p = prepared
    p.client.get_server_version.side_effect = RuntimeError("unexpected protocol response")
    with pytest.raises(CarlaReviewError):
        carla_review.preflight_carla(p.xosc, p.xosc, 2, p.directory)
    p.client.get_server_version.assert_called_once()
    p.sleep.assert_not_called()
    assert not (p.directory / "carla_rpc.json").exists()


def test_map_mutation_is_not_replayed_on_timeout(prepared):
    p = prepared
    p.world.get_map.return_value.name = "Carla/Maps/Town10HD_Opt"
    p.client.load_world.side_effect = RuntimeError("RPC timeout")
    with pytest.raises(CarlaReviewError):
        carla_review.preflight_carla(p.xosc, p.xosc, 2, p.directory)
    p.client.load_world.assert_called_once_with(carla_review.TOWN)
    p.sleep.assert_not_called()
    p.popen.assert_not_called()
