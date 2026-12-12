"""Lô biến thể theo mức nguy hiểm (R51): hạn ngạch, miền nới, khử trùng, thiếu ứng viên."""
import numpy as np
import pytest
from scenariominer.param_assist import criticality as c
from scenariominer.param_assist import derived as d
from scenariominer.pipeline_core.variants import allowed_range_for_observed, parameter_bounds
from test_param_assist_derived import make_braking, make_logical, make_pedestrian


def _fixed_parameters(logical):
    """Min = Max = giá trị đo: tầng 1 chỉ có đúng một bộ (trùng kịch bản gốc)."""
    return [dict(p, range_min=p["observed"], range_max=p["observed"]) for p in d.default_parameters(logical)]


# ---------------------------------------------------------------- hạn ngạch

@pytest.mark.parametrize("count,expected", [
    (10, {"va_cham": 3, "nghiem_trong": 3, "nhe": 2, "khong": 2}),
    (5, {"va_cham": 2, "nghiem_trong": 1, "nhe": 1, "khong": 1}),
    (1, {"va_cham": 1, "nghiem_trong": 0, "nhe": 0, "khong": 0}),
    (20, {"va_cham": 6, "nghiem_trong": 6, "nhe": 4, "khong": 4}),
])
def test_quotas_follow_weights_and_prefer_dangerous_levels(count, expected):
    assert c.quotas(count) == expected


def test_quotas_always_sum_to_count():
    for count in range(c.COUNT_MIN, c.COUNT_MAX + 1):
        assert sum(c.quotas(count).values()) == count


# ---------------------------------------------------------------- miền nới

@pytest.mark.parametrize("make", [make_logical, make_braking, make_pedestrian])
def test_widened_ranges_contain_saved_and_stay_inside_policy(make):
    logical = make()
    ranges = d.ranges_from_parameters(d.default_parameters(logical), logical)
    wide = c.widened_ranges(logical, ranges)
    assert wide.keys() == ranges.keys()
    observed = d.observed_values(logical)
    units = d.units(logical["event_type"])
    for key, (lo, hi) in ranges.items():
        wlo, whi = wide[key]
        assert wlo <= lo and whi >= hi
        _, v1_hi = allowed_range_for_observed(logical["event_type"], key, observed[key], units[key])
        policy = parameter_bounds(logical["event_type"], key)
        assert whi <= max(hi, v1_hi) + 1e-9
        if policy is not None:
            assert wlo >= min(lo, policy[0]) - 1e-9 and whi <= max(hi, policy[1]) + 1e-9


# ---------------------------------------------------------------- chọn lô

@pytest.mark.parametrize("make", [make_logical, make_braking, make_pedestrian])
def test_selection_matches_quota_and_predicted_levels(make):
    logical = make()
    out = c.select_by_criticality(logical, d.default_parameters(logical), 10, seed=7)
    assert out["mode"] == "criticality" and out["requested"] == 10
    assert len(out["selected"]) == sum(s["selected"] for s in out["strata"])
    assert [s["level"] for s in out["strata"]] == list(c.LEVELS)
    wide = out["widened_ranges"]
    ranges = out["ranges"]
    for item in out["selected"]:
        result = d.evaluate(logical, item["values"])
        assert result["predicted_conflict"] == item["predicted_level"]
        assert result["min_ttc"] == item["predicted_min_ttc"]
        assert not [code for code in result["rejections"] if code not in d.relaxable_codes(logical["event_type"])]
        outside = any(not ranges[k][0] - 1e-6 <= v <= ranges[k][1] + 1e-6 for k, v in item["values"].items())
        assert item["widened"] == outside
        if outside:
            assert wide is not None
            assert all(wide[k][0] - 1e-6 <= v <= wide[k][1] + 1e-6 for k, v in item["values"].items())
    if out["enough"]:
        for stratum in out["strata"]:
            if stratum["available"] >= stratum["quota"]:
                assert stratum["selected"] >= stratum["quota"]


def test_cut_in_fixture_fills_every_level_inside_saved_ranges():
    logical = make_logical()
    out = c.select_by_criticality(logical, d.default_parameters(logical), 10, seed=3)
    assert out["enough"] and out["widened_ranges"] is None
    assert {s["level"]: s["selected"] for s in out["strata"]} == c.quotas(10)


def test_selected_values_are_not_duplicates():
    logical = make_pedestrian()
    out = c.select_by_criticality(logical, d.default_parameters(logical), 20, seed=11)
    scale = out["widened_ranges"] or out["ranges"]
    keys = [k for k in sorted(scale) if scale[k][1] - scale[k][0] > 1e-9]
    points = [np.array([(item["values"][k] - scale[k][0]) / (scale[k][1] - scale[k][0]) for k in keys])
              for item in out["selected"]]
    for i in range(len(points)):
        for j in range(i):
            assert np.linalg.norm(points[i] - points[j]) >= c.DUPLICATE_DISTANCE


def test_existing_variants_are_avoided():
    logical = make_logical()
    params = d.default_parameters(logical)
    first = c.select_by_criticality(logical, params, 10, seed=5)
    again = c.select_by_criticality(logical, params, 10, seed=5,
                                    existing=[item["values"] for item in first["selected"]])
    assert not {tuple(sorted(i["values"].items())) for i in first["selected"]} & \
        {tuple(sorted(i["values"].items())) for i in again["selected"]}


def test_short_levels_are_filled_from_other_levels(monkeypatch):
    # Tắt miền nới: mức thiếu ứng viên chuyển phần thiếu cho mức khác, tổng vẫn đủ nếu còn ứng viên.
    monkeypatch.setattr(c, "widened_ranges", lambda logical, ranges: dict(ranges))
    logical = make_braking()
    out = c.select_by_criticality(logical, d.default_parameters(logical), 10, seed=2)
    assert len(out["selected"]) == 10 and out["enough"]
    short = [s for s in out["strata"] if s["available"] < s["quota"]]
    for stratum in short:
        assert stratum["selected"] == stratum["available"]
    if short:
        assert any(s["selected"] > s["quota"] for s in out["strata"])


def test_no_candidates_returns_empty_selection_without_error(monkeypatch):
    # Min = Max ở mọi tham số và không nới: bộ duy nhất trùng kịch bản gốc, nên lô rỗng.
    monkeypatch.setattr(c, "widened_ranges", lambda logical, ranges: dict(ranges))
    logical = make_logical()
    out = c.select_by_criticality(logical, _fixed_parameters(logical), 10, seed=1)
    assert out["selected"] == [] and out["enough"] is False
    assert all(s["selected"] == 0 for s in out["strata"])


def test_count_out_of_bounds_raises():
    logical = make_logical()
    with pytest.raises(ValueError):
        c.select_by_criticality(logical, d.default_parameters(logical), 0)
    with pytest.raises(ValueError):
        c.select_by_criticality(logical, d.default_parameters(logical), c.COUNT_MAX + 1)


def test_summary_message():
    assert c.summary_message(8, 10) == "Tạo được 8/10 biến thể từ kịch bản gốc."
