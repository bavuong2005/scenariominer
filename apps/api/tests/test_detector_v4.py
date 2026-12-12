"""Detector 4.0.0 (R54) trên quỹ đạo tổng hợp: xe bị ảnh hưởng bắt buộc cho phanh gấp và người đi bộ,
cut-in bỏ ca xe chen không đổi làn.

Quỹ đạo dựng theo dạng đầu ra của `preprocess_tracks`: 110 frame @10 Hz, x/y đã trừ gốc.
"""
import numpy as np
import pandas as pd
import pytest
from matplotlib.path import Path as MplPath
from scenariominer.pipeline_core.cutin_path import detect_cut_ins_path
from scenariominer.pipeline_core.detect import DETECTOR_CFG, detect_hard_braking, detect_ped_crossing

FR = np.arange(110)
T = FR * 0.1
NO_MAP = {"lanes": {}, "crossings": []}
# lòng đường |y| <= 3,5 m (R60: người đi bộ phải có lúc ở trên lòng đường)
ROAD = {"lanes": {"R": {"poly": MplPath(np.array([[-300.0, -3.5], [300.0, -3.5], [300.0, 3.5], [-300.0, 3.5]]))}},
        "crossings": []}


def track(tid, x, y, otype="vehicle", cat=2):
    x = np.broadcast_to(np.asarray(x, float), T.shape).copy()
    y = np.broadcast_to(np.asarray(y, float), T.shape).copy()
    vx, vy = np.gradient(x, 0.1), np.gradient(y, 0.1)
    v = np.hypot(vx, vy)
    a = np.gradient(v, 0.1)
    return pd.DataFrame(dict(track_id=tid, object_type=otype, category=cat, timestep=FR, x=x, y=y,
                             heading=np.arctan2(vy, vx) if otype != "pedestrian" else np.arctan2(vy, vx),
                             vx=vx, vy=vy, speed_rep=v, accel_rep=a, accel_pos=a, accel_implausible=False,
                             is_ego=tid == "AV"))


def scene(*tracks):
    return pd.concat(tracks, ignore_index=True)


def braking_x(x0=0.0, v0=15.0, t0=4.0, decel=5.0, dur=2.0):
    """vị trí xe chạy v0 rồi phanh `decel` trong `dur` giây từ t0, sau đó giữ tốc độ"""
    v = np.where(T < t0, v0, np.where(T < t0 + dur, v0 - decel * (T - t0), v0 - decel * dur))
    return x0 + np.r_[0, np.cumsum((v[1:] + v[:-1]) / 2 * 0.1)]


# ---------------------------------------------------------------- phanh gấp

def test_hard_braking_needs_a_follower():
    lead = track("L", braking_x(x0=40.0), 0.0)
    assert detect_hard_braking(scene(lead)) == []


def test_hard_braking_with_close_follower_records_it():
    lead = track("L", braking_x(x0=40.0), 0.0)
    fol = track("F", 20.0 + 15.0 * T, 0.0)                    # 20 m sau, cùng tốc độ: THW ~1 s
    ev = detect_hard_braking(scene(lead, fol))
    assert len(ev) == 1
    e = ev[0]
    assert (e["actor_id"], e["other_id"]) == ("L", "F")
    assert e["follower_min_thw"] <= DETECTOR_CFG["BRAKE_FOLLOW_THW"]
    assert e["follower_is_ego"] is False and e["min_accel"] < DETECTOR_CFG["BRAKE_THR"]


@pytest.mark.parametrize("fx,fy", [(-60.0, 0.0),    # quá xa: THW > 3 s, TTC > 3 s
                                   (20.0, 3.5)])    # làn bên cạnh
def test_hard_braking_ignores_unaffected_vehicles(fx, fy):
    lead = track("L", braking_x(x0=40.0), 0.0)
    other = track("F", fx + 15.0 * T, fy)
    assert detect_hard_braking(scene(lead, other)) == []


def test_follower_choice_prefers_most_threatened():
    lead = track("L", braking_x(x0=60.0), 0.0)
    near = track("N", 40.0 + 15.0 * T, 0.0)
    far = track("F", 10.0 + 15.0 * T, 0.0)
    assert [e["other_id"] for e in detect_hard_braking(scene(lead, near, far))] == ["N"]


# ---------------------------------------------------------------- người đi bộ

def car(v=10.0, tid="C"):
    return track(tid, v * T, 0.0)


def ped(x, y, tid="P"):
    return track(tid, x, y, otype="pedestrian", cat=2)


def test_pedestrian_entering_in_front_of_car():
    ev = detect_ped_crossing(scene(car(), ped(40.0, -5.0 + 1.4 * T)), ROAD)
    assert len(ev) == 1
    e = ev[0]
    assert e["on_road_frames"] >= DETECTOR_CFG["PED_ROAD_MIN_FRAMES"]
    assert (e["actor_id"], e["other_id"], e["event_type"]) == ("P", "C", "pedestrian_crossing")
    assert e["min_ttc"] <= DETECTOR_CFG["PED_TTC"] and e["crossing_angle"] > 80
    assert e["vehicle_is_ego"] is False and e["in_crosswalk_ratio"] == 0.0


def test_pedestrian_walking_parallel_is_ignored():
    # đi cùng chiều trong hành lang, phía trước: sẽ bị đuổi kịp nhưng đi song song, không băng qua
    assert detect_ped_crossing(scene(car(), ped(40.0 + 1.4 * T, 1.5)), NO_MAP) == []


@pytest.mark.parametrize("vehicle", [car(v=1.0),                     # xe gần như đứng yên
                                     track("C", -200.0 + 10.0 * T, 0.0)])   # xe còn rất xa: TTC > 3 s
def test_pedestrian_without_threatening_vehicle_is_ignored(vehicle):
    assert detect_ped_crossing(scene(vehicle, ped(40.0, -5.0 + 1.4 * T)), NO_MAP) == []


def test_pedestrian_behind_car_is_ignored():
    assert detect_ped_crossing(scene(car(), ped(-20.0, -5.0 + 1.4 * T)), NO_MAP) == []


def test_one_event_per_pedestrian_when_two_vehicles_conflict():
    a = track("A", 10.0 * T, -1.75)                     # hai chiều ngược nhau, cùng tới chỗ người đi bộ
    b = track("B", 85.0 - 10.0 * T, 1.75)
    ev = detect_ped_crossing(scene(a, b, ped(40.0, -5.0 + 1.4 * T)), ROAD)
    assert len(ev) == 1 and ev[0]["other_id"] in ("A", "B")


def test_pedestrian_never_on_road_is_ignored():
    """R60: cùng quỹ đạo nhưng bản đồ không có làn/vạch qua đường ở đó (người chỉ đi trên vỉa hè)."""
    assert detect_ped_crossing(scene(car(), ped(40.0, -5.0 + 1.4 * T)), NO_MAP) == []


def test_pedestrian_already_crossed_when_car_arrives_is_ignored():
    # người đi bộ băng qua xong ~2 s trước khi xe tới
    assert detect_ped_crossing(scene(track("C", -30.0 + 10.0 * T, 0.0), ped(40.0, -3.0 + 1.4 * T)), NO_MAP) == []


# ---------------------------------------------------------------- người đi bộ, R61 (4.3.0; PED_MAX_GAP 20 m từ 4.4.0)

# lòng đường rộng cho các ca R61: |y| <= 10 m và cả vùng rẽ x >= 30 m
WIDE = {"lanes": {"R": {"poly": MplPath(np.array([[-300.0, -10.0], [300.0, -10.0], [300.0, 10.0], [-300.0, 10.0]]))},
                  "T": {"poly": MplPath(np.array([[30.0, -100.0], [60.0, -100.0], [60.0, 100.0], [30.0, 100.0]]))}},
        "crossings": []}


def test_pedestrian_far_ahead_of_fast_car_is_ignored():
    """R61 (2): xe 15 m/s, người băng qua lúc còn cách đầu xe 30–57 m: TTC <= 3 s nhưng khoảng hở > `PED_MAX_GAP`
    (20 m) và > 25 m (`PED_PASS_GAP_MAX`, R62)."""
    # người băng qua y = 0 lúc t ≈ 3,6 s ở x = 100; đầu xe tới đó lúc t ≈ 6,5 s -> lúc người trong hành lang xe cách > 30 m
    fast = track("C", 15.0 * T, 0.0)
    assert detect_ped_crossing(scene(fast, ped(100.0, -5.0 + 1.4 * T)), WIDE) == []
    # cùng xe, người băng qua sát trước đầu xe (hở < 20 m) vẫn được bắt
    ev = detect_ped_crossing(scene(fast, ped(70.0, -5.0 + 1.4 * T)), WIDE)
    assert len(ev) == 1 and ev[0]["min_gap"] <= DETECTOR_CFG["PED_MAX_GAP"]


def _turning_car(v=6.0, radius=15.0, x_turn=30.0):
    """chạy thẳng theo +x tới x_turn rồi rẽ phải 90° bán kính radius, sau đó đi theo −y"""
    s = v * T
    arc = np.pi / 2 * radius
    x = np.where(s < x_turn, s, np.where(s < x_turn + arc, x_turn + radius * np.sin((s - x_turn) / radius), x_turn + radius))
    y = np.where(s < x_turn, 0.0, np.where(s < x_turn + arc, -radius * (1 - np.cos((s - x_turn) / radius)), -radius - (s - x_turn - arc)))
    return track("C", x, y)


def test_turning_car_sweeping_over_sidewalk_pedestrian_is_ignored():
    """R61 (1): xe rẽ phải, đầu xe trong lúc rẽ chĩa vào người đi trên vỉa hè phía trước (thẳng hướng cũ) nhưng xe
    không đi qua đó; hệ thân xe tức thời (4.2.0) bắt nhầm."""
    p = ped(52.0, -14.0 + 1.0 * T)     # đi theo +y ở x = 52, ngoài đường đi của xe (xe ra ở x = 45)
    assert detect_ped_crossing(scene(_turning_car(), p), WIDE) == []


def test_turning_car_into_crossing_pedestrian_is_detected():
    """R61 (1): người băng qua nhánh đường xe rẽ vào; theo heading lúc trước khi rẽ người không ở trước đầu xe."""
    p = ped(45.0 + 1.4 * (9.0 - T), -20.0)     # băng qua nhánh x = 45 (đi theo −x) ở y = −20 lúc t = 9 s
    ev = detect_ped_crossing(scene(_turning_car(), p), WIDE)
    assert len(ev) == 1 and ev[0]["other_id"] == "C" and ev[0]["entry_frames"] >= 1


@pytest.mark.parametrize("side", [-1.0, 1.0])     # hai phía đường
def test_pedestrian_stopping_in_adjacent_lane_is_ignored(side):
    """R61 (3): người đi về phía đường xe đi (dự đoán đi thẳng: vào hành lang lúc xe tới), dừng ở làn bên cạnh cách
    tâm đường đi 2,9 m rồi quay lại; không bao giờ vào đường xe đi. Bỏ điều kiện (3) thì bị bắt."""
    tt = (6.5 - 2.9) / 1.2
    p = ped(30.0, side * (6.5 - 1.2 * np.where(T < tt, T, tt - (T - tt))))
    assert len(detect_ped_crossing(scene(car(), p), WIDE, dict(DETECTOR_CFG, PED_ENTRY_MARGIN=99.0))) == 1
    assert detect_ped_crossing(scene(car(), p), WIDE) == []
    # đi tiếp qua đường trước khi xe tới: bắt
    assert len(detect_ped_crossing(scene(car(), ped(40.0, side * (6.5 - 1.2 * T))), WIDE)) == 1


def _band(cl, half=1.75):
    d = np.gradient(cl, axis=0)
    n = np.c_[-d[:, 1], d[:, 0]] / np.hypot(d[:, 0], d[:, 1])[:, None]
    return MplPath(np.vstack([cl + half * n, (cl - half * n)[::-1]]))


def test_path_after_track_end_follows_map_lane():
    """R61 (1): track xe kết thúc ở đầu làn rẽ trái; nối thẳng thì người băng qua đường thẳng phía trước bị bắt,
    nối theo làn bản đồ (cung rẽ) thì không (review 4.3.0, 0a8f17d6-0)."""
    th = np.radians(np.linspace(0, 90, 19))
    arc = np.c_[15 * np.sin(th), 15 * (1 - np.cos(th))]                 # rẽ trái bán kính 15 m từ (0, 0)
    appr = np.array([[-80.0, 0.0], [0.0, 0.0]])
    crossing = MplPath(np.array([[10.0, -6.0], [18.0, -6.0], [18.0, 3.0], [10.0, 3.0]]))
    lanes = {"A": dict(cl=appr, poly=_band(np.linspace(appr[0], appr[1], 20)), succ=["T"]),
             "T": dict(cl=arc, poly=_band(arc), succ=[])}
    car_ = track("C", -52.5 + 5.0 * T, 0.0)                              # tới x = 2 ở frame cuối, chưa rẽ
    p = ped(14.0, np.where(T < 7.5, -4.0, -4.0 + 1.2 * (T - 7.5)))      # băng qua y = 0 ở x = 14 cuối log
    straight = detect_ped_crossing(scene(car_, p), {"lanes": {}, "crossings": [crossing]})
    assert len(straight) == 1                                             # không có làn: nối thẳng, bắt
    assert detect_ped_crossing(scene(car_, p), {"lanes": lanes, "crossings": [crossing]}) == []


def test_parked_car_with_jittering_track_is_ignored():
    """R61 (4): xe đỗ, vị trí nhiễu ±0,5 m chu kỳ 1 s: tốc độ đo tới ~3 m/s nhưng dịch chuyển thật trong 1 s ≈ 0."""
    parked = track("C", 20.0 + 0.5 * np.sin(2 * np.pi * T), 0.0)
    assert parked.speed_rep.max() > DETECTOR_CFG["PED_VEH_V_MIN"]
    assert detect_ped_crossing(scene(parked, ped(30.0, -5.0 + 1.4 * T)), WIDE) == []


# ---------------------------------------------------------------- người đi bộ, R62 (4.4.0)

def _yielding_car():
    """8 m/s, phanh 2 m/s² từ t = 1 s, dừng ở x = 30 lúc t = 5 s rồi đứng tới hết log"""
    return track("C", braking_x(x0=6.0, v0=8.0, t0=1.0, decel=2.0, dur=4.0), 0.0)


def _ped_after_stop(x):
    return ped(x, np.where(T < 5.0, -4.0, -4.0 + 1.4 * (T - 5.0)))       # băng qua y = 0 lúc t ≈ 7,9 s


def test_car_stopped_for_crossing_pedestrian_is_detected():
    """R62: xe dừng trước chỗ người băng qua (hở ~5,5 m), người qua trước đầu xe lúc xe đứng: không có TTC, vẫn bắt
    (review 4.3.0: 0af1fb2e-bo0, 0c7bbc91-bo*)."""
    ev = detect_ped_crossing(scene(_yielding_car(), _ped_after_stop(38.0)), ROAD)
    assert len(ev) == 1
    e = ev[0]
    assert e["other_id"] == "C" and e["pass_frames"] >= DETECTOR_CFG["PED_CONFLICT_MIN_FRAMES"]
    assert e["min_ttc"] is None or e["min_ttc"] > DETECTOR_CFG["PED_TTC"]
    assert e["pass_gap_min"] <= DETECTOR_CFG["PED_PASS_GAP_MIN"]


def test_stopped_car_far_from_crossing_or_parked_is_ignored():
    """R62: xe dừng mà người băng qua cách đầu xe > 10 m (`PED_PASS_GAP_MIN`) không bắt; xe đỗ cả log (không lúc nào
    dịch chuyển thật trong ±5 s) không bắt dù người qua sát trước đầu."""
    assert detect_ped_crossing(scene(_yielding_car(), _ped_after_stop(48.0)), ROAD) == []
    parked = track("C", 30.0, 0.0)
    assert detect_ped_crossing(scene(parked, _ped_after_stop(38.0)), ROAD) == []


def test_pedestrian_clearing_just_ahead_of_moving_car_is_detected():
    """R62: xe 8 m/s, người băng nhanh qua dải thân xe lúc đầu xe còn cách 10–17 m (xe tới chỗ đó trong < 3 s) rồi ra
    khỏi trước khi xe tới (review 4.3.0: 0c5927ae-bo1)."""
    ev = detect_ped_crossing(scene(car(v=8.0), ped(50.0, -4.0 + 2.5 * (T - 3.0))), ROAD)
    assert len(ev) == 1 and ev[0]["pass_frames"] >= DETECTOR_CFG["PED_CONFLICT_MIN_FRAMES"]


# ---------------------------------------------------------------- cut-in: xe chen phải đổi làn

def _shift(y0, y1, t0, t1):
    s = np.clip((T - t0) / (t1 - t0), 0, 1)
    return y0 + (y1 - y0) * (1 - np.cos(np.pi * s)) / 2


def _cut_scene():
    fol = track("F", 10 * T, 0.0)
    cut = track("C", 15.0 + 10 * T, _shift(3.5, 0.0, 3.0, 5.0))
    return scene(fol, cut)


def _lanes_by_y(xy, _heading):
    return np.array(["L1" if y > 1.75 else "L0" for y in xy[:, 1]], dtype=object)


def test_cut_in_kept_when_cutter_changes_lane():
    ev = detect_cut_ins_path(_cut_scene(), DETECTOR_CFG, _lanes_by_y, {"L0": [], "L1": []})
    assert [(e["actor_id"], e["other_id"], e["cutter_lane_change"]) for e in ev] == [("C", "F", True)]


def test_cut_in_dropped_when_cutter_follows_its_lane():
    # làn sau khi vào là successor của làn lúc tiếp cận => xe chen đi theo làn (vd. làn rẽ qua giao lộ)
    assert detect_cut_ins_path(_cut_scene(), DETECTOR_CFG, _lanes_by_y, {"L1": ["L0"], "L0": []}) == []


def test_cut_in_dropped_when_cutter_keeps_one_lane():
    def same_lane(xy, _h):
        return np.array(["L"] * len(xy), dtype=object)
    assert detect_cut_ins_path(_cut_scene(), DETECTOR_CFG, same_lane, {"L": []}) == []


def test_cut_in_kept_as_r43_when_lane_unknown():
    def unknown(xy, _h):
        return np.array([None] * len(xy), dtype=object)
    ev = detect_cut_ins_path(_cut_scene(), DETECTOR_CFG, unknown, {})
    assert [e["cutter_lane_change"] for e in ev] == [None]
