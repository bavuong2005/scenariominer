"""Hold the endpoint while an operator restarts CARLA for renderer settings."""

import sys
import time
from pathlib import Path

from scenariominer.carla_endpoint import admission_endpoint

directory = Path(sys.argv[1])
directory.mkdir(parents=True, exist_ok=True)
done = directory / "restart_confirmed"
done.unlink(missing_ok=True)
with admission_endpoint("visual-quality-restart", directory, wait_seconds=5):
    print("ENDPOINT_LOCKED", flush=True)
    deadline = time.monotonic() + 180
    while not done.exists():
        if time.monotonic() > deadline:
            (directory / "recovery_required").touch()
            raise RuntimeError("CARLA restart not confirmed")
        time.sleep(1)
