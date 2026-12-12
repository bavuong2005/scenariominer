import copy

import pytest
from scenariominer.pipeline_core.variants import apply_parameter_values, editable_parameter_keys


def test_pedestrian_values_update_generator_inputs_without_touching_source():
    source = {
        "event_type": "pedestrian_crossing", "duration": 8.0, "t_event": 3.0,
        "ego_v0": 8.0, "ped_v": 1.0, "gap0": 20.0, "event_dur": 2.0,
    }
    original = copy.deepcopy(source)

    variant = apply_parameter_values(source, {
        "start_time": 3.5, "ego_speed": 7.5, "pedestrian_speed": 1.2,
        "initial_distance": 22.0, "crossing_duration": 2.4,
    })

    assert source == original
    assert (variant["t_event"], variant["ego_v0"], variant["ped_v"]) == (3.5, 7.5, 1.2)
    assert (variant["gap0"], variant["event_dur"], variant["duration"], variant["crossing_distance"]) == (22.0, 2.4, 8.0, 2.88)


def test_hard_braking_keeps_selected_speed_and_duration_consistent():
    source = {"event_type": "hard_braking", "duration": 8.0, "t_event": 2.0,
              "brake_v_start": 15.0, "brake_v_end": 5.0, "brake_decel": 5.0,
              "actor_v1": 5.0, "event_dur": 2.0}

    variant = apply_parameter_values(source, {
        "start_time": 2.5, "speed_before": 16.0, "speed_after": 4.0, "brake_duration": 3.0,
    })

    assert variant["brake_decel"] == 4.0
    assert variant["actor_v1"] == 4.0
    assert variant["duration"] == 8.0


def test_output_metrics_are_not_generator_inputs():
    assert "min_distance" not in editable_parameter_keys("pedestrian_crossing")
    with pytest.raises(ValueError, match="không thể nhập"):
        apply_parameter_values({"event_type": "pedestrian_crossing", "duration": 5.0}, {"min_distance": 1.0})


def test_variant_bounds_policy_rejects_out_of_range_and_cross_field_violations():
    source_cut_in = {
        "event_type": "cut_in", "duration": 10.0, "lc_start": 2.0,
        "lc_duration": 2.5, "gap0": 15.0, "ego_v0": 12.0,
    }
    with pytest.raises(ValueError, match="lane_change_duration"):
        apply_parameter_values(source_cut_in, {
            "start_time": 2.0, "lane_change_duration": 1.0, "initial_gap": 15.0, "ego_speed": 12.0,
        })
    with pytest.raises(ValueError, match="Tổng thời điểm bắt đầu"):
        apply_parameter_values(source_cut_in, {
            "start_time": 10.0, "lane_change_duration": 6.0, "initial_gap": 15.0, "ego_speed": 12.0,
        })

    source_brake = {
        "event_type": "hard_braking", "duration": 8.0, "t_event": 2.0,
        "brake_v_start": 15.0, "brake_v_end": 5.0, "brake_decel": 5.0,
        "actor_v1": 5.0, "event_dur": 2.0,
    }
    with pytest.raises(ValueError, match="giảm tốc ít nhất"):
        apply_parameter_values(source_brake, {
            "start_time": 2.0, "speed_before": 10.0, "speed_after": 9.5, "brake_duration": 2.0,
        })


def test_update_variant_bounds_persists_edited_min_max(tmp_path):
    from scenariominer.pipeline_core.variants import BOUNDS_PATH, load_variant_bounds, update_variant_bounds

    copy_path = tmp_path / "variant_bounds.json"
    copy_path.write_text(BOUNDS_PATH.read_text(encoding="utf-8"), encoding="utf-8")

    update_variant_bounds("cut_in", {"ego_speed": (4.0, 28.0)}, path=copy_path)
    reloaded = load_variant_bounds(copy_path)
    assert reloaded["cut_in"]["parameters"]["ego_speed"]["min"] == 4.0
    assert reloaded["cut_in"]["parameters"]["ego_speed"]["max"] == 28.0


def test_allowed_range_for_observed_anchors_to_log_and_handles_zero():
    from scenariominer.pipeline_core.variants import allowed_range_for_observed

    assert allowed_range_for_observed("cut_in", "ego_speed", 10.0, "m/s") == (0.0, 20.0)
    assert allowed_range_for_observed("hard_braking", "speed_after", 0.0, "m/s") == (0.0, 5.0)
    assert allowed_range_for_observed("pedestrian_crossing", "pedestrian_speed", 2.0, "m/s") == (0.0, 3.0)


def test_sample_concrete_variants_returns_accepted_and_v2_rejected():
    from scenariominer.pipeline_core.variants import sample_concrete_variants

    logical = {
        "event_type": "hard_braking", "duration": 8.0, "t_event": 2.0,
        "brake_v_start": 15.0, "brake_v_end": 5.0, "brake_decel": 5.0,
        "actor_v1": 5.0, "event_dur": 2.0,
    }
    parameters = [
        {"key": "start_time", "range_min": 1.0, "range_max": 3.0},
        {"key": "speed_before", "range_min": 12.0, "range_max": 20.0},
        {"key": "speed_after", "range_min": 0.0, "range_max": 16.0},
        {"key": "brake_duration", "range_min": 0.5, "range_max": 3.0},
    ]
    res = sample_concrete_variants(logical, parameters, count=10, seed=24)
    assert res["requested"] == 10
    assert len(res["accepted"]) + len(res["rejected"]) == 10
    assert len(res["rejected"]) >= 1
