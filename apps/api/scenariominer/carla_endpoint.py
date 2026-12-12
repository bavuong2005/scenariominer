"""One CARLA world owner across review dispatch and pre-publication admission."""

import hashlib
import os
import time
from contextlib import contextmanager

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert

from .db import SessionLocal, engine
from .models import CarlaEndpoint
from .pipeline_core.carla_review import CarlaReviewError


def endpoint_identity():
    endpoint = os.environ.get("CARLA_HOST", "localhost") + ":" + os.environ.get("CARLA_PORT", "2000")
    key = int.from_bytes(hashlib.sha256(endpoint.encode()).digest()[:8], "big", signed=True)
    return endpoint, key


@contextmanager
def endpoint_lock(key):
    """Try one session lock; never return a possibly locked connection to the pool."""
    with engine.connect() as connection:
        locked = False
        try:
            try:
                locked = bool(connection.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": key}))
            except BaseException:
                # The server may have acquired the lock before the reply was lost.
                connection.invalidate()
                raise
            yield locked
        finally:
            if locked:
                try:
                    # A failed transaction must not prevent the session-level unlock.
                    connection.rollback()
                    if not connection.scalar(text("SELECT pg_advisory_unlock(:key)"), {"key": key}):
                        raise CarlaReviewError("Không xác nhận được nhả khóa endpoint CARLA.", infrastructure=True)
                except BaseException:
                    connection.invalidate()
                    raise


def locked_endpoint(db, endpoint_id):
    """Caller holds the advisory lock; insertion and the fresh row lock share one transaction."""
    db.execute(insert(CarlaEndpoint).values(id=endpoint_id, state="idle").on_conflict_do_nothing())
    return db.get(CarlaEndpoint, endpoint_id, populate_existing=True, with_for_update=True)


@contextmanager
def admission_endpoint(owner, directory, *, wait_seconds=300):
    """Hold the dispatcher's session-level lock for exactly one preflight, not the whole Run.

    A lost process leaves the endpoint non-idle, just as a lost review dispatcher
    does. Releasing a PostgreSQL lock alone is never proof that the world is clean.
    """
    if not os.getenv("CARLA_HOST") or not os.getenv("SCENARIO_RUNNER_ROOT"):
        raise CarlaReviewError("Worker chưa có cấu hình CARLA/ScenarioRunner để kiểm chứng Town05.",
                               infrastructure=True)
    if engine.dialect.name != "postgresql":
        raise CarlaReviewError("Town05 admission cần khóa endpoint PostgreSQL.", infrastructure=True)
    endpoint_id, key = endpoint_identity()
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        with endpoint_lock(key) as locked:
            if locked:
                with SessionLocal() as db:
                    endpoint = locked_endpoint(db, endpoint_id)
                    if endpoint.state != "idle" or endpoint.owner is not None:
                        endpoint.state = "recovery"
                        db.commit()
                        raise CarlaReviewError("Endpoint CARLA cần recovery trước khi kiểm chứng Town05.",
                                               infrastructure=True)
                    from .carla_dispatch import next_job

                    pending = next_job(db, endpoint.interactive_streak or 0)
                    claimed = pending is None or not pending.priority
                    if claimed:
                        endpoint.owner, endpoint.state = owner, "running"
                        endpoint.interactive_streak = 0
                        db.commit()
                # Closing the session ends the row/job transaction before a defer
                # releases the advisory lock. The next attempt reads fresh state.
                if claimed:
                    unexpected = False
                    try:
                        yield
                    except CarlaReviewError:
                        raise
                    except BaseException:
                        unexpected = True
                        raise
                    finally:
                        recovery = unexpected or (directory / "recovery_required").exists()
                        with SessionLocal() as db:
                            endpoint = db.get(CarlaEndpoint, endpoint_id, populate_existing=True, with_for_update=True)
                            if endpoint is not None and endpoint.owner == owner:
                                endpoint.state = "recovery" if recovery else "idle"
                                endpoint.owner = owner if recovery else None
                                db.commit()
                        if recovery and not unexpected:
                            raise CarlaReviewError("Không xác nhận được dọn dẹp CARLA; endpoint cần recovery.",
                                                   infrastructure=True)
                    return
        time.sleep(0.5)
    raise CarlaReviewError("Hết thời gian chờ endpoint CARLA. Hãy kiểm tra worker và chạy lại.",
                           infrastructure=True)
