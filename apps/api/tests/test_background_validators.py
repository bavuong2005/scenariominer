import pytest
from scenariominer.pipeline_core.physics_check import tracking_errors
from scenariominer.pipeline_core.validators import validate_concrete, validate_ranges


def tracking(errors):
    times = [i * .1 for i in range(len(errors))]
    actual = {"entities": {"Ego": {"t": times, "speed": [10 + x for x in errors]}}}
    reference = {"entities": {"Ego": {"t": times, "speed": [10.] * len(times)}}}
    return tracking_errors(actual, reference)


@pytest.mark.parametrize("errors", [[1.5] * 10, [0, 2, 0], [2] * 4 + [0] + [2] * 4])
def test_short_or_boundary_tracking(errors):
    assert tracking(errors) == []


def test_sustained_tracking_at_exact_duration():
    result = tracking([2] * 6)
    assert len(result) == 1
    assert result[0]["actor"] == "Ego"
    assert result[0]["end_time"] == .5
    assert result[0]["carla_speed"] == 12
    assert result[0]["reference_speed"] == 10


def test_domain_rejects_pedestrian_100():
    with pytest.raises(ValueError, match="pedestrian_speed"):
        validate_ranges([dict(key="pedestrian_speed", range_min=1, range_max=100)])


def test_concrete_rejects_impossible_braking():
    with pytest.raises(ValueError, match="8 m/s"):
        validate_concrete(dict(event_type="hard_braking", duration=5,
                               brake_v_start=12, brake_v_end=4, event_dur=.2))


def test_policy_change_rescores_same_samples():
    from scenariominer.pipeline_core.physics_check import PHYSICS_LIMITS

    entity = {"t": [0, .1, .2, .3, .4, .5], "speed": [12.] * 6}
    reference = {"entities": {"Ego": {**entity, "speed": [10.] * 6}}}
    actual = {"entities": {"Ego": entity, "Actor": {**entity, "speed": [10.] * 6}}}
    assert len(tracking_errors(actual, reference)) == 1
    assert not tracking_errors(actual, reference, {**PHYSICS_LIMITS, "carla_tracking_speed_error": 2.5})


def test_gap_breaks_sustained_interval():
    entity = {"t": [0, .1, .2, .5, .6, .7], "speed": [12.] * 6}
    reference = {"entities": {"Ego": {**entity, "speed": [10.] * 6}}}
    assert not tracking_errors({"entities": {"Ego": entity}}, reference)
