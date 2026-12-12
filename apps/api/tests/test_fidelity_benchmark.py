"""Unit tests for R45: 3-tier fidelity metrics and pedestrian V3 tracking threshold."""

import math

from scenariominer.pipeline_core.physics_check import tracking_errors
from scenariominer.pipeline_core.simulate import (
    conflict_match,
    log_safety_metrics,
    trajectory_fidelity,
    trajectory_safety_metrics,
    ttc_error,
)


def test_pedestrian_uses_stricter_v3_tracking_threshold_than_vehicle():
    t = [round(i * 0.1, 2) for i in range(11)]
    ref_v = [1.2] * len(t)
    carla_v = [0.4] * len(t)  # 0.8 m/s error: > 0.5 m/s (ped), < 1.5 m/s (vehicle)

    ped_ref = {"actor_kind": "pedestrian", "entities": {"Actor": {"t": t, "speed": ref_v}}}
    ped_carla = {"actor_kind": "pedestrian", "entities": {"Actor": {"t": t, "speed": carla_v}}}
    assert len(tracking_errors(ped_carla, ped_ref)) == 1
    assert tracking_errors(ped_carla, ped_ref)[0]["limit"] == 0.5

    car_ref = {"actor_kind": "car", "entities": {"Actor": {"t": t, "speed": ref_v}}}
    car_carla = {"actor_kind": "car", "entities": {"Actor": {"t": t, "speed": carla_v}}}
    assert tracking_errors(car_carla, car_ref) == []


def test_conflict_match_and_ttc_error_handle_infinity():
    assert conflict_match("nghiem_trong", "nghiem_trong") == {"exact": True, "within_one": True, "level_diff": 0}
    assert conflict_match("nhe", "nghiem_trong") == {"exact": False, "within_one": True, "level_diff": 1}
    assert conflict_match("khong", "va_cham") == {"exact": False, "within_one": False, "level_diff": 3}

    assert ttc_error(1.2, 1.5) == 0.3
    assert ttc_error(math.inf, 1.5) is None
    assert ttc_error(math.inf, math.inf) is None


def test_log_and_trajectory_safety_and_fidelity_metrics():
    t = [0.0, 0.5, 1.0, 1.5, 2.0]
    logical = {
        "event_type": "hard_braking",
        "ego_synthetic": False,
        "log_t": t,
        "log_rel": [[20.0 - 4.0 * x, 0.0] for x in t],
        "ego_profile": [[0.0, 10.0], [2.0, 10.0]],
        "actor_profile": [[0.0, 6.0], [2.0, 6.0]],
    }
    traj = {
        "actor_kind": "car",
        "entities": {
            "Ego": {"t": t, "x": [10.0 * x for x in t], "y": [0.0] * 5, "h": [0.0] * 5, "speed": [10.0] * 5},
            "Actor": {"t": t, "x": [20.0 + 6.0 * x for x in t], "y": [0.0] * 5, "h": [0.0] * 5, "speed": [6.0] * 5},
        },
    }
    log_m = log_safety_metrics(logical)
    sim_m = trajectory_safety_metrics(traj)
    assert log_m["min_dist"] == 12.0 and sim_m["min_dist"] == 12.0
    assert log_m["conflict_level"] == sim_m["conflict_level"]

    fid = trajectory_fidelity(logical, traj)
    assert fid["ade"] == 0.0
    assert fid["speed_rmse_ego"] == 0.0
    assert fid["speed_rmse_actor"] == 0.0
    assert fid["min_dist_error_abs"] == 0.0
    assert fid["conflict_match"]["exact"] is True
