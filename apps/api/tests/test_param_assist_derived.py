"""R45/R46: mô hình động học nhanh, đại lượng dẫn xuất và giải ngược cho ba loại tình huống."""
import json
from pathlib import Path

import pytest
from scenariominer.param_assist import derived as d

DEMO_LOGICAL = Path(__file__).resolve().parents[3] / "data" / "demo_xosc" / "logical.json"


def flat(v, duration):
    return [[float(t), v] for t in range(int(duration) + 1)]


def make_logical(ego=20.0, actor=15.0, gap0=30.0, lc_start=2.0, lc_duration=2.0, duration=8.0,
                 actor_profile=None):
    """Cut-in tổng hợp, tốc độ không đổi: đáp án tính tay được."""
    return dict(event_type="cut_in", duration=duration, ego_v0=ego, actor_v0=actor,
                ego_profile=flat(ego, duration), actor_profile=actor_profile or flat(actor, duration),
                gap0=gap0, lat0=3.0, lc_start=lc_start, lc_duration=lc_duration,
                lc_duration_defaulted=False, t_event=lc_start, event_dur=3.0, ego_synthetic=False)


def make_braking(ego=15.0, lead=15.0, gap0=30.0, t_event=2.0, v_start=15.0, v_end=5.0, dur=2.0,
                 duration=8.0, ego_synthetic=False):
    """Xe trước 15 m/s, phanh 5 m/s² trong 2 s từ t = 2 s, rồi giữ 5 m/s."""
    return dict(event_type="hard_braking", duration=duration, ego_v0=ego, actor_v0=lead,
                ego_profile=flat(ego, duration), actor_profile=flat(lead, duration),
                gap0=gap0, lat0=0.0, t_event=t_event, event_dur=dur, brake_v_start=v_start,
                brake_v_end=v_end, brake_decel=(v_start - v_end) / dur, actor_v1=v_end,
                ego_synthetic=ego_synthetic)


def make_pedestrian(ego=5.0, ped=1.5, gap0=30.0, lat0=-5.0, duration=8.0, ped_profile=None):
    """Người đi bộ băng thẳng qua đường tại x = 30 m, từ phải (y = −5) sang trái."""
    profile = ped_profile or flat(ped, duration)
    path, y = [], lat0
    for (t0, v0), (t1, v1) in zip([[0.0, profile[0][1]]] + profile[:-1], profile):
        y += (t1 - t0) * (v0 + v1) / 2
        path.append([t1, gap0, round(y, 6)])
    return dict(event_type="pedestrian_crossing", duration=duration, ego_v0=ego, actor_v0=profile[0][1],
                ego_profile=flat(ego, duration), actor_profile=profile, actor_path=path,
                gap0=gap0, lat0=lat0, t_event=2.0, event_dur=3.0, ped_v=ped, ped_dir=1.0,
                ego_synthetic=False)


# ---------------------------------------------------------------- cut-in

def test_observed_values_map_logical_fields():
    assert d.observed_values(make_logical()) == {
        "start_time": 2.0, "lane_change_duration": 2.0, "initial_gap": 30.0,
        "ego_speed": 20.0, "actor_speed": 15.0}


def test_cut_in_derived_quantities_match_hand_calculation():
    r = d.evaluate(make_logical())
    # khoảng hở cản–cản tại lc_start = 30 + (15 − 20)·2 − 4,5
    assert r["gap_at_lc_start"] == pytest.approx(15.5, abs=1e-3)
    assert r["ttc_at_lc_start"] == pytest.approx(15.5 / 5, abs=1e-3)
    assert r["min_gap"] == pytest.approx(30 - 5 * 8 - 4.5, abs=1e-3)  # nhỏ nhất ở cuối, t = 8 s
    assert r["thw_at_entry"] == pytest.approx((30 - 5 * 3 - 4.5) / 20, abs=1e-3)
    assert r["feasible"] and r["rejections"] == []
    assert r["model_version"] == d.MODEL_VERSION and r["event_type"] == "cut_in"


def test_cut_in_min_ttc_counts_only_after_entering_ego_lane():
    r = d.evaluate(make_logical())
    # actor vào hành lang ego (|dy| < 1,8) khi pha hình sin qua ~ 0,6 => t ≈ 3,1 s
    # TTC lúc đó ≈ (30 − 5·3,1 − 4,5) / 5 ≈ 2,0 s; sau đó giảm tới va chạm (khoảng hở về 0 lúc t = 5,1 s)
    assert r["collision"] is True and r["min_ttc"] == 0.0
    assert r["predicted_conflict"] == "va_cham"
    slower = d.evaluate(make_logical(ego=16.0, gap0=40.0))
    assert slower["collision"] is False and slower["predicted_conflict"] == "khong"


def test_actor_speed_scales_init_and_profile_without_touching_source():
    source = make_logical()
    q = d.apply_values(source, {"actor_speed": 18.0})
    assert q["actor_v0"] == 18.0 and q["actor_scale"] == pytest.approx(1.2)
    assert source["actor_v0"] == 15.0 and "actor_scale" not in source
    assert q["actor_profile"][0][1] * q["actor_scale"] == pytest.approx(q["actor_v0"])


def test_faster_actor_has_no_ttc_and_breaks_cut_in_thw():
    r = d.evaluate(make_logical(), {"actor_speed": 25.0})
    assert r["ttc_at_lc_start"] is None
    assert r["rejections"] == ["NOT_CUT_IN_THW"]


def test_actor_behind_ego_at_lane_change_is_rejected_first():
    r = d.evaluate(make_logical(), {"ego_speed": 30.0})
    assert r["rejections"][0] == "ACTOR_NOT_AHEAD"
    assert r["gap_at_lc_start"] < 0 and r["ttc_at_lc_start"] == 0.0


def test_slow_ego_is_rejected():
    r = d.evaluate(make_logical(ego=1.5, actor=1.0, gap0=8.0))
    assert "EGO_TOO_SLOW" in r["rejections"]


def test_lane_change_too_short_fails_v2():
    r = d.evaluate(make_logical(), {"lane_change_duration": 1.0})
    assert r["rejections"] == ["CONCRETE_INVALID"] and r["gap_at_lc_start"] is None


def test_actor_speed_needs_moving_actor_in_log():
    r = d.evaluate(make_logical(actor=0.3), {"actor_speed": 2.0})
    assert r["rejections"] == ["CONCRETE_INVALID"]


def test_scaled_profile_beyond_accel_limit_is_rejected():
    profile = [[0.0, 15.0], [1.0, 15.0]] + [[float(t), 19.5] for t in range(2, 9)]
    logical = make_logical(actor_profile=profile)
    assert "PROFILE_ACCEL_EXCEEDED" not in d.evaluate(logical)["rejections"]  # 4,5 m/s² trong log
    r = d.evaluate(logical, {"actor_speed": 18.0})  # nhân 1,2 thành 5,4 m/s² > 5
    assert "PROFILE_ACCEL_EXCEEDED" in r["rejections"]


def test_out_of_range_uses_given_ranges():
    r = d.evaluate(make_logical(), ranges={"ego_speed": (10.0, 18.0)})
    assert r["rejections"][0] == "OUT_OF_RANGE"


def test_grid_edges_are_not_out_of_range():
    logical = make_logical()
    ranges = {k: (v * 0.8, v * 1.2) for k, v in d.observed_values(logical).items()}
    _, rejected = d.filter_candidates(logical, d.grid(ranges, 3), ranges=ranges)
    assert "OUT_OF_RANGE" not in rejected


def test_constraint_on_ttc_keeps_only_matching_candidates():
    logical = make_logical()
    ranges = {"ego_speed": (14.0, 26.0), "actor_speed": (10.0, 20.0)}
    candidates = d.grid(ranges, 7)
    constraints = [{"quantity": "ttc_at_lc_start", "min": 1.5, "max": 3.0}]
    kept, rejected = d.filter_candidates(logical, candidates, constraints, ranges)
    assert kept and len(kept) + sum(rejected.values()) == len(candidates)
    assert rejected.get(d.CONSTRAINT_CODE, 0) > 0
    for values in kept:
        ttc = d.evaluate(logical, values)["ttc_at_lc_start"]
        assert 1.5 - 1e-6 <= ttc <= 3.0 + 1e-6


def test_check_feasibility_summarises_grid_and_picks_levels():
    logical = make_logical()
    ranges = {"ego_speed": (14.0, 26.0), "actor_speed": (10.0, 20.0)}
    summary = d.check_feasibility(logical, ranges, [{"quantity": "ttc_at_lc_start", "max": 3.0}], levels=5)
    assert summary["total"] == 25
    assert summary["feasible_count"] + sum(summary["rejected_by_reason"].values()) == 25
    lo, hi = summary["bounds"]["ego_speed"]
    assert 14.0 <= lo <= hi <= 26.0
    assert d.auto_levels(5) == 5 and d.auto_levels(6) == 4 and d.auto_levels(2) == 9
    full = {k: (v * 0.8, v * 1.2) for k, v in d.observed_values(logical).items()}
    assert d.check_feasibility(logical, full)["total"] <= d.GRID_BUDGET


def test_shrink_box_keeps_region_where_most_points_pass():
    import numpy as np

    axes = [np.arange(5.0), np.arange(5.0)]
    ok = np.zeros((5, 5), bool)
    ok[3:, 1:4] = True                      # vùng đạt: trục 1 mức 3–4, trục 2 mức 1–3
    ok[0, 0] = True                         # một điểm lẻ không kéo hộp ra
    box, ratio = d.shrink_box(axes, ok)
    assert box == [(3, 4), (1, 3)] and ratio == 1.0
    assert d.shrink_box(axes, np.ones((5, 5), bool)) == ([(0, 4), (0, 4)], 1.0)


def test_suggested_box_has_higher_yield_than_whole_domain():
    logical = make_logical()
    ranges = {k: (v * 0.8, v * 1.2) for k, v in d.observed_values(logical).items()}
    summary = d.check_feasibility(logical, ranges, [{"quantity": "ttc_at_lc_start", "min": 1.5, "max": 3.0}])
    assert summary["feasible_count"] > 0
    assert summary["suggested_yield"] >= min(d.BOX_TARGET, 1.0) or summary["suggested"] != summary["bounds"]
    assert summary["suggested_yield"] > summary["feasible_count"] / summary["total"]
    for key, (lo, hi) in summary["suggested"].items():
        assert ranges[key][0] - 1e-6 <= lo <= hi <= ranges[key][1] + 1e-6


def test_infinite_ttc_only_satisfies_lower_bound():
    r = d.evaluate(make_logical(), {"actor_speed": 25.0})
    assert d.satisfies(r, [{"quantity": "ttc_at_lc_start", "min": 3.0}])
    assert not d.satisfies(r, [{"quantity": "ttc_at_lc_start", "min": 1.5, "max": 3.0}])


def test_validate_constraints_reports_schema_errors():
    allowed = d.quantities(make_logical())
    assert d.validate_constraints([{"quantity": "ttc_at_lc_start", "min": 1.5, "max": 3.0}], allowed) == []
    errors = d.validate_constraints([
        {"quantity": "speed_limit", "min": 1},
        {"quantity": "min_gap"},
        {"quantity": "initial_gap", "min": float("nan")},
        {"quantity": "ego_speed", "min": 20, "max": 10},
        {"quantity": "brake_decel", "min": 3},          # đại lượng của loại khác
        {"quantity": "thw_at_entry", "max": 1},         # chỉ đọc
    ], allowed)
    assert len(errors) == 6


def test_demo_cut_in_is_feasible_and_not_closing():
    logical = json.loads(DEMO_LOGICAL.read_text(encoding="utf-8"))
    r = d.evaluate(logical)
    assert r["feasible"]
    assert r["ttc_at_lc_start"] is None  # xe chen nhanh hơn ego trong log
    assert r["gap_at_lc_start"] > 0


# ---------------------------------------------------------------- hard braking

def test_braking_inputs_include_ego_speed_and_gap_from_log_ego_only():
    assert d.input_keys(make_braking()) == (
        "start_time", "speed_before", "speed_after", "brake_duration", "ego_speed", "initial_gap")
    assert d.input_keys(make_braking(ego_synthetic=True)) == (
        "start_time", "speed_before", "speed_after", "brake_duration")
    r = d.evaluate(make_braking(ego_synthetic=True), {"ego_speed": 18.0})
    assert r["rejections"] == ["CONCRETE_INVALID"]


def test_braking_derived_quantities_match_hand_calculation():
    r = d.evaluate(make_braking())
    # cùng 15 m/s tới t = 2 s: khoảng hở 30 − 4,5; không tiếp cận nên không có TTC lúc phanh
    assert r["brake_decel"] == pytest.approx(5.0)
    assert r["gap_at_brake_start"] == pytest.approx(25.5, abs=1e-3)
    assert r["ttc_at_brake_start"] is None
    # xe trước mất 10 m trong pha phanh, rồi 10 m/s chênh: chạm lúc t = 4 + 15,5/10 = 5,55 s
    assert r["min_gap"] == pytest.approx(25.5 - 10 - 40, abs=1e-2)
    assert r["collision"] is True and r["predicted_conflict"] == "va_cham"
    assert r["feasible"]


def test_braking_ttc_at_brake_start_with_faster_ego():
    r = d.evaluate(make_braking(), {"ego_speed": 20.0, "initial_gap": 40.0})
    # khoảng hở lúc t = 2: 40 − 4,5 − 5·2 = 25,5; tiếp cận 5 m/s
    assert r["gap_at_brake_start"] == pytest.approx(25.5, abs=1e-3)
    assert r["ttc_at_brake_start"] == pytest.approx(5.1, abs=1e-3)


def test_braking_far_lead_has_no_conflict():
    r = d.evaluate(make_braking(), {"initial_gap": 60.0, "speed_after": 10.0})   # 60 m = trần policy
    assert r["collision"] is False and r["predicted_conflict"] == "khong"


def test_soft_braking_is_not_hard_braking():
    r = d.evaluate(make_braking(), {"speed_after": 13.0})     # 1 m/s² < 3
    assert r["rejections"] == ["NOT_HARD_BRAKING"]


def test_lead_ramp_before_braking_respects_accel_limit():
    # 15 → 26 m/s trong 2 s trước phanh = 5,5 m/s² > 5
    r = d.evaluate(make_braking(), {"speed_before": 26.0, "brake_duration": 3.0})
    assert "PROFILE_ACCEL_EXCEEDED" in r["rejections"]


def test_braking_beyond_policy_fails_v2():
    r = d.evaluate(make_braking(), {"speed_after": 0.0, "brake_duration": 1.5})   # 10 m/s² > 8
    assert r["rejections"] == ["CONCRETE_INVALID"]


def test_braking_constraint_on_min_ttc():
    logical = make_braking()
    ranges = {"ego_speed": (10.0, 18.0), "initial_gap": (30.0, 60.0), "speed_after": (3.0, 9.0)}
    summary = d.check_feasibility(logical, ranges, [{"quantity": "min_ttc", "min": 1.5, "max": 3.0}])
    assert summary["feasible_count"] > 0
    kept, _ = d.filter_candidates(logical, d.grid(ranges, 5), [{"quantity": "min_ttc", "min": 1.5, "max": 3.0}],
                                  ranges)
    for values in kept:
        assert 1.5 - 1e-6 <= d.evaluate(logical, values)["min_ttc"] <= 3.0 + 1e-6


# ---------------------------------------------------------------- người đi bộ

def test_pedestrian_inputs_exclude_unused_timing_keys():
    assert d.input_keys(make_pedestrian()) == ("ego_speed", "pedestrian_speed", "initial_distance")
    r = d.evaluate(make_pedestrian(), {"start_time": 1.0})
    assert r["rejections"] == ["CONCRETE_INVALID"]


def test_pedestrian_derived_quantities_match_hand_calculation():
    r = d.evaluate(make_pedestrian())
    # vào hành lang ego (|y| < 1,2) lúc t = 3,8/1,5 ≈ 2,53 s; ego ở 12,67 m
    assert r["ttc_at_entry"] == pytest.approx((30 - 12.667 - 2.55) / 5, abs=0.03)
    # ra khỏi hành lang lúc t ≈ 4,13 s: TTC nhỏ nhất (30 − 20,67 − 2,55) / 5
    assert r["min_ttc"] == pytest.approx((30 - 20.667 - 2.55) / 5, abs=0.03)
    assert r["collision"] is False and r["predicted_conflict"] == "nghiem_trong"
    assert r["ped_speed_max"] == pytest.approx(1.5)
    assert r["feasible"]


def test_initial_distance_moves_the_whole_path():
    source = make_pedestrian()
    q = d.apply_values(source, {"initial_distance": 40.0})
    assert q["gap0"] == 40.0 and all(pt[1] == 40.0 for pt in q["actor_path"])
    assert all(pt[1] == 30.0 for pt in source["actor_path"])
    r = d.evaluate(source, {"initial_distance": 40.0})
    assert r["ttc_at_entry"] == pytest.approx((40 - 12.667 - 2.55) / 5, abs=0.03)


def test_pedestrian_speed_scales_profile_and_init():
    q = d.apply_values(make_pedestrian(), {"pedestrian_speed": 3.0})
    assert q["ped_v"] == 3.0 and q["actor_scale"] == pytest.approx(2.0)
    r = d.evaluate(make_pedestrian(), {"pedestrian_speed": 3.0})
    # vào hành lang lúc t = 3,8/3 ≈ 1,27 s: ego ở 6,33 m
    assert r["ttc_at_entry"] == pytest.approx((30 - 6.333 - 2.55) / 5, abs=0.03)


def test_pedestrian_peak_speed_over_limit_is_rejected():
    profile = [[0.0, 1.0], [1.0, 2.0], [2.0, 2.6], [3.0, 2.0], [4.0, 1.4], [5.0, 1.0],
               [6.0, 1.0], [7.0, 1.0], [8.0, 1.0]]
    logical = make_pedestrian(ped=1.5, ped_profile=profile)
    assert d.evaluate(logical)["feasible"]
    r = d.evaluate(logical, {"pedestrian_speed": 1.8})    # đỉnh 2,6 × 1,2 = 3,12 > 3
    assert r["rejections"] == ["PED_SPEED_EXCEEDED"]


def test_pedestrian_walking_away_from_ego_lane_has_no_entry():
    r = d.evaluate(make_pedestrian(lat0=3.0))     # bắt đầu bên trái, đi tiếp sang trái
    assert r["ttc_at_entry"] is None and r["min_ttc"] is None
    assert r["predicted_conflict"] == "khong"


def test_default_parameters_use_suggested_ranges():
    params = {p["key"]: p for p in d.default_parameters(make_pedestrian())}
    assert set(params) == {"ego_speed", "pedestrian_speed", "initial_distance"}
    assert params["pedestrian_speed"]["range_min"] == pytest.approx(1.2)
    assert params["pedestrian_speed"]["range_max"] == pytest.approx(1.8)


# ---------------------------------------------------------------- cách A: lọc và chọn lô

def test_select_batch_keeps_only_passing_and_spreads_over_target():
    logical = make_logical()
    ranges = {k: (v * 0.8, v * 1.2) for k, v in d.observed_values(logical).items()}
    constraints = [{"quantity": "ttc_at_lc_start", "min": 1.5, "max": 3.0}]
    out = d.select_batch(logical, ranges, constraints, size=10, seed=3)
    assert out["enough"] and len(out["selected"]) == 10 and out["target"] == "ttc_at_lc_start"
    assert out["feasible_count"] >= 10 and out["sampled"] <= d.MAX_CANDIDATES
    ttcs = [d.evaluate(logical, v, ranges)["ttc_at_lc_start"] for v in out["selected"]]
    assert all(1.5 - 1e-6 <= t <= 3.0 + 1e-6 for t in ttcs)
    # chọn đều: có bộ ở cả nửa dưới và nửa trên của khoảng mục tiêu
    assert min(ttcs) < 2.25 < max(ttcs)
    assert d.select_batch(logical, ranges, constraints, size=10, seed=3) == out   # lặp lại được


def test_select_batch_reports_shortfall():
    logical = make_logical()
    ranges = {"ego_speed": (16.0, 24.0)}
    out = d.select_batch(logical, ranges, [{"quantity": "ttc_at_lc_start", "min": 0.1, "max": 0.2}],
                         size=5, max_candidates=600)
    assert out["selected"] == [] and not out["enough"] and out["sampled"] == 600
    assert out["rejected_by_reason"][d.CONSTRAINT_CODE] > 0


def test_preview_batch_summarises_passing_candidates():
    logical = make_braking()
    ranges = {"ego_speed": (10.0, 18.0), "initial_gap": (30.0, 60.0), "speed_after": (3.0, 9.0)}
    pv = d.preview_batch(logical, ranges, [{"quantity": "min_ttc", "min": 1.5, "max": 3.0}], size=20, samples=600)
    assert pv["sampled"] == 600 and pv["feasible_count"] > 0
    assert pv["yield"] == round(pv["feasible_count"] / 600, 4)
    assert pv["enough"] == (pv["feasible_count"] >= 20)
    assert len(pv["distribution"]) == d.BINS and pv["distribution"][0]["from"] == 1.5
    for key, (lo, hi) in pv["kept_ranges"].items():
        assert ranges[key][0] - 1e-3 <= lo <= hi <= ranges[key][1] + 1e-3
    assert 1 <= len(pv["examples"]) <= 3


def test_preview_without_constraint_still_drops_unrealistic_candidates():
    logical = make_logical()
    pv = d.preview_batch(logical, {"ego_speed": (10.0, 40.0)}, [], samples=400)
    assert pv["target"] is None and pv["distribution"] == []
    assert pv["rejected_by_reason"].get("ACTOR_NOT_AHEAD", 0) > 0


# ---------------------------------------------------------------- bỏ điều kiện đúng chuẩn (relax)

def test_relax_lets_ego_overtake_cases_through():
    logical = make_logical()
    ranges = {"ego_speed": (20.0, 32.0), "actor_speed": (12.0, 15.0)}
    overtake = [{"quantity": "gap_at_lc_start", "min": None, "max": 0.0}]   # xe chen ở sau ego lúc chen
    strict = d.preview_batch(logical, ranges, overtake, samples=300)
    assert strict["feasible_count"] == 0
    assert strict["rejected_by_reason"].get("ACTOR_NOT_AHEAD", 0) > 0
    relaxed = d.preview_batch(logical, ranges, overtake, samples=300, relax=["ACTOR_NOT_AHEAD", "NOT_CUT_IN_THW"])
    assert relaxed["feasible_count"] > 0 and relaxed["relax"] == ["ACTOR_NOT_AHEAD", "NOT_CUT_IN_THW"]
    kept, _ = d.filter_candidates(logical, d.grid(ranges, 5), overtake, ranges,
                                  relax=["ACTOR_NOT_AHEAD", "NOT_CUT_IN_THW"])
    assert kept and all(d.evaluate(logical, v)["gap_at_lc_start"] <= 0 for v in kept)


def test_relax_never_skips_hard_conditions():
    # V2 (thời gian đổi làn quá ngắn) vẫn chặn dù bỏ hết điều kiện đúng chuẩn
    logical = make_logical()
    codes = d.classify(logical, [{"lane_change_duration": 1.0}], relax=d.relaxable_codes("cut_in"))
    assert codes == ["CONCRETE_INVALID"]


def test_validate_relax_per_event_type():
    assert d.validate_relax(["NOT_HARD_BRAKING"], "hard_braking") == []
    assert len(d.validate_relax(["NOT_HARD_BRAKING", "CONCRETE_INVALID"], "cut_in")) == 2
    assert d.relaxable_codes("pedestrian_crossing") == ()
