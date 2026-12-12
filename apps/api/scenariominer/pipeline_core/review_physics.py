"""Job-local CARLA evidence. Never changes scenario validation or review eligibility."""

import csv
import hashlib
import json
import math
import threading
from pathlib import Path

import numpy as np

from .physics_check import PHYSICS_LIMITS, carla_csv_to_trajectory, check_carla


class TelemetryCleanupError(RuntimeError):
    """Recorder resources could not be confirmed released."""


class Telemetry:
    def __init__(self, world, actors, carla):
        self.world, self.actors = world, actors
        self.rows, self.sensors, self.hits = [], [], {}
        self.lock = threading.Lock()
        self.callback = None
        self.error = False
        self.errors = []
        try:
            for role, actor in actors.items():
                if actor.type_id.startswith("vehicle."):
                    sensor = world.spawn_actor(world.get_blueprint_library().find("sensor.other.collision"),
                                               carla.Transform(), attach_to=actor)
                    self.sensors.append(sensor)
                    sensor.listen(lambda event, role=role: self.collision(role, event))
            self.callback = world.on_tick(self.tick)
        except Exception:
            self.error = True
            self.errors.append("RECORDER_INIT_FAILED")
            self.close()

    def collision(self, role, event):
        with self.lock:
            self.hits[role] = event.other_actor.type_id

    def tick(self, snapshot):
        try:
            rows = []
            for role, actor in self.actors.items():
                state = snapshot.find(actor.id)
                if state is None:
                    continue
                tf, velocity = state.get_transform(), state.get_velocity()
                control = actor.get_control()
                with self.lock:
                    collision = self.hits.pop(role, "")
                rows.append(dict(frame=snapshot.frame, sim_time=snapshot.timestamp.elapsed_seconds,
                                 role=role, type_id=actor.type_id, x=tf.location.x, y=tf.location.y,
                                 yaw_deg=tf.rotation.yaw, speed=math.hypot(velocity.x, velocity.y),
                                 brake=getattr(control, "brake", ""),
                                 throttle=getattr(control, "throttle", ""),
                                 steer=getattr(control, "steer", ""), gear=getattr(control, "gear", ""),
                                 collision_with=collision))
            with self.lock:
                self.rows.extend(rows)
        except Exception:
            self.error = True
            if "RECORDER_TICK_FAILED" not in self.errors:
                self.errors.append("RECORDER_TICK_FAILED")

    def close(self):
        failed = False
        if self.callback is not None:
            try:
                self.world.remove_on_tick(self.callback)
            except Exception:
                self.error = True
                failed = True
            self.callback = None
        for sensor in self.sensors:
            for operation in (sensor.stop, sensor.destroy):
                try:
                    if operation() is False:
                        failed = True
                except Exception:
                    failed = True
        self.sensors.clear()
        if failed:
            self.error = True
            self.errors.append("RECORDER_CLEANUP_FAILED")
            raise TelemetryCleanupError("CARLA telemetry cleanup could not be confirmed")

    def write(self, directory):
        with self.lock:
            rows = list(self.rows)
        if rows:
            with (directory / "control_log.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
        (directory / "telemetry.json").write_text(
            json.dumps({"error": self.error, "errors": self.errors}), encoding="utf-8")


def evaluate(directory: Path, source: Path):
    result = dict(status="inconclusive", reason="Thiếu dữ liệu hoặc chưa xác nhận đồng bộ thời gian.",
                  version=PHYSICS_LIMITS["version"], map="Town05", video_time_offset=None,
                  reference_sha256=None, metrics={}, violations=[], comparison={})
    result["vehicle_model"] = "vehicle.audi.a2"
    result["controller"] = "ScenariominerVehicleControl"
    result["simulator_version"] = "0.9.16"
    result["speed_series"] = {}
    result["policy"] = PHYSICS_LIMITS
    result["reason_code"] = "EVIDENCE_MISSING_OR_INVALID"
    try:
        result["map"] = json.loads((directory / "manifest.json").read_text(encoding="utf-8")).get("map", "Town05")
    except (OSError, ValueError, AttributeError):
        pass
    try:
        result["source_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
        reference_bytes = (source.parent / "trajectory.json").read_bytes()
        result["reference_sha256"] = hashlib.sha256(reference_bytes).hexdigest()
        reference = json.loads(reference_bytes)
        metadata = json.loads((directory / "telemetry.json").read_text(encoding="utf-8"))
        if metadata["error"]:
            result["reason_code"] = "RECORDER_UNRELIABLE"
            result["recorder_errors"] = metadata.get("errors", [])
            return result
        trajectory = carla_csv_to_trajectory(directory / "control_log.csv")
        if not trajectory.get("init_velocity"):
            result["reason_code"] = "INITIAL_VELOCITY_NOT_OBSERVED"
            return result
        for role in ("Ego", "Actor"):
            entity = trajectory["entities"].get(role)
            ref = reference.get("entities", {}).get(role)
            if not entity or not ref or len(entity["t"]) < 10 or len(ref["t"]) < 10:
                result["reason_code"] = f"INSUFFICIENT_SAMPLES:{role}"
                return result
            for key in ("t", "x", "y", "speed"):
                if not np.isfinite(entity[key]).all() or not np.isfinite(ref[key]).all():
                    result["reason_code"] = f"NONFINITE_SERIES:{role}:{key}"
                    return result
            if np.any(np.diff(entity["t"]) <= 0) or np.any(np.diff(ref["t"]) <= 0):
                result["reason_code"] = f"NONMONOTONIC_TIME:{role}"
                return result
            if ref["t"][0] != 0 or entity["t"][-1] < ref["t"][-1] - 0.15:
                result["reason_code"] = f"INCOMPLETE_TIME_COVERAGE:{role}"
                return result
            # Do not guess t=0 when capture missed the initial velocity assignment.
            if ref["speed"][0] > 0.3 and role not in trajectory["init_velocity"]:
                result["reason_code"] = f"INITIAL_VELOCITY_NOT_OBSERVED:{role}"
                return result
            if np.max(np.diff(entity["t"])) > 0.15:
                result["reason_code"] = f"TELEMETRY_TIME_GAP:{role}"
                return result
            if np.max(np.diff(ref["t"])) > 0.15:
                result["reason_code"] = f"REFERENCE_TIME_GAP:{role}"
                return result
            count = int(np.sum(np.asarray(entity["t"]) <= ref["t"][-1]))
            for key, values in list(entity.items()):
                if isinstance(values, list):
                    entity[key] = values[:count]
        checked = check_carla(trajectory, reference)
        result.update(checked, reason=None, reason_code=None)
        result["tracking_status"] = "warning" if any(
            item["code"] == "TRACKING_ERROR" for item in checked["violations"]) else "passed"
        result["physics_status"] = "warning" if any(
            item["code"] != "TRACKING_ERROR" for item in checked["violations"]) else "passed"
        for role in ("Ego", "Actor"):
            entity, ref = trajectory["entities"][role], reference["entities"][role]
            t = np.asarray(entity["t"])
            keep = t <= ref["t"][-1]
            error = np.asarray(entity["speed"])[keep] - np.interp(t[keep], ref["t"], ref["speed"])
            result["comparison"][role] = dict(speed_rms=round(float(np.sqrt(np.mean(error ** 2))), 3),
                                              speed_max_abs=round(float(np.abs(error).max()), 3))
            indices = np.linspace(0, len(t[keep]) - 1, min(200, len(t[keep])), dtype=int)
            result["speed_series"][role] = [
                [round(float(t[keep][i]), 3), round(float(np.asarray(entity["speed"])[keep][i]), 3),
                 round(float(np.interp(t[keep][i], ref["t"], ref["speed"])), 3)] for i in indices]
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        result.update(status="inconclusive", reason="Dữ liệu kiểm chứng thiếu hoặc không hợp lệ.",
                      comparison={}, speed_series={}, violations=[], metrics={})
        return result
    return result
