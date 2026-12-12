"""Short-lived worker observations, independent of simulation jobs."""

import json
import os
import threading
from datetime import UTC, datetime

from redis import Redis

from .config import REDIS_URL

PREFIX = "scenariominer:health:"


def connection():
    return Redis.from_url(REDIS_URL, socket_connect_timeout=1, socket_timeout=1)


def observe_carla():
    try:
        import carla

        client = carla.Client(os.environ["CARLA_HOST"], int(os.getenv("CARLA_PORT", "2000")))
        client.set_timeout(2.0)
        client.get_server_version()
        return "connected"
    except Exception:
        return "unavailable"


def publish(stop):
    is_carla = bool(os.getenv("CARLA_HOST"))
    while not stop.is_set():
        observation = {"carla": observe_carla()} if is_carla else {}
        observation["checked_at"] = datetime.now(UTC).isoformat()
        try:
            with connection() as redis:
                redis.set(PREFIX + ("carla" if is_carla else "worker"), json.dumps(observation), ex=30)
        except Exception:
            pass  # Health reporting must never terminate the task worker.
        stop.wait(10)


def start_monitor():
    stop = threading.Event()
    threading.Thread(target=publish, args=(stop,), daemon=True, name="service-health").start()
    return stop


def read_services(carla_enabled):
    try:
        with connection() as redis:
            worker, carla = [json.loads(value) if value else None for value in
                             redis.mget(PREFIX + "worker", PREFIX + "carla")]
        return {
            "worker": {"status": "responding" if worker else "no_heartbeat",
                       "checked_at": worker.get("checked_at") if worker else None},
            "carla": {"status": (carla.get("carla", "unknown") if carla else "no_heartbeat")
                      if carla_enabled else "disabled",
                      "checked_at": carla.get("checked_at") if carla_enabled and carla else None},
        }
    except Exception:
        return {"worker": {"status": "unknown", "checked_at": None},
                "carla": {"status": "unknown" if carla_enabled else "disabled", "checked_at": None}}
