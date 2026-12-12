import json
from unittest.mock import MagicMock

from scenariominer import service_health


def mock_redis(monkeypatch, values):
    redis = MagicMock()
    redis.__enter__.return_value = redis
    redis.mget.return_value = values
    monkeypatch.setattr(service_health, "connection", lambda: redis)
    return redis


def test_worker_heartbeat_does_not_imply_carla_connected(monkeypatch):
    stamp = "2026-11-28T00:00:00+00:00"
    mock_redis(monkeypatch, [json.dumps({"checked_at": stamp}),
                             json.dumps({"checked_at": stamp, "carla": "unavailable"})])
    result = service_health.read_services(True)
    assert result["worker"] == {"status": "responding", "checked_at": stamp}
    assert result["carla"]["status"] == "unavailable"


def test_expired_or_missing_heartbeat_is_not_reported_as_healthy(monkeypatch):
    mock_redis(monkeypatch, [None, None])
    assert service_health.read_services(True)["worker"]["status"] == "no_heartbeat"
    assert service_health.read_services(True)["carla"]["status"] == "no_heartbeat"
    assert service_health.read_services(False)["carla"]["status"] == "disabled"


def test_redis_failure_is_unknown_not_disconnected(monkeypatch):
    redis = mock_redis(monkeypatch, [None, None])
    redis.mget.side_effect = ConnectionError("private internal endpoint")
    result = service_health.read_services(True)
    assert result["worker"]["status"] == result["carla"]["status"] == "unknown"
    assert "private" not in str(result)


def test_publish_has_ttl_and_carla_probe_runs_only_on_carla_worker(monkeypatch):
    redis = mock_redis(monkeypatch, [None, None])
    stop = MagicMock()
    stop.is_set.side_effect = [False, True]
    monkeypatch.setenv("CARLA_HOST", "configured-server")
    monkeypatch.setattr(service_health, "observe_carla", lambda: "connected")
    service_health.publish(stop)
    args, kwargs = redis.set.call_args
    assert args[0] == service_health.PREFIX + "carla"
    assert json.loads(args[1])["carla"] == "connected"
    assert kwargs["ex"] == 30
    stop.wait.assert_called_once_with(10)
