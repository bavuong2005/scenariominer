"""Detector cut-in theo đường đi thực tế (R43) trên quỹ đạo tổng hợp.

Quỹ đạo dựng theo dạng đầu ra của `preprocess_tracks`: 110 frame @10 Hz, x/y đã trừ gốc, heading và
speed_rep suy từ chuyển động.
"""
import math
from types import MappingProxyType

import numpy as np
import pandas as pd
import pytest
from scenariominer.pipeline_core.cutin_path import detect_cut_ins_path
from scenariominer.pipeline_core.detect import DETECTOR_CFG

FR = np.arange(110)
T = FR * 0.1


def track(tid, x, y, otype="vehicle", cat=2, keep=None):
    x = np.broadcast_to(np.asarray(x, float), T.shape)
    y = np.broadcast_to(np.asarray(y, float), T.shape)
    dx, dy = np.gradient(x, 0.1), np.gradient(y, 0.1)
    d = pd.DataFrame(dict(track_id=tid, object_type=otype, category=cat, timestep=FR, x=x, y=y,
                          heading=np.arctan2(dy, dx), speed_rep=np.hypot(dx, dy), accel_implausible=False))
    return d if keep is None else d[keep]


def shift(y0, y1, t0, t1):
    """dịch ngang mượt (nửa chu kỳ cos) từ y0 sang y1 trong [t0, t1]"""
    s = np.clip((T - t0) / (t1 - t0), 0, 1)
    return y0 + (y1 - y0) * (1 - np.cos(np.pi * s)) / 2


def scene(*tracks):
    return pd.concat(tracks, ignore_index=True)


def follower(tid="F", **kw):
    return track(tid, 10 * T, 0.0, **kw)


def cutter(y0=3.5, x0=15.0, v=10.0, **kw):
    return track("C", x0 + v * T, shift(y0, 0.0, 3.0, 5.0), **kw)


def detect(trk):
    return detect_cut_ins_path(trk, DETECTOR_CFG)


def test_lane_change_ahead_is_cut_in():
    ev = detect(scene(follower(), cutter()))
    assert len(ev) == 1
    e = ev[0]
    assert (e["event_type"], e["actor_id"], e["other_id"], e["side"]) == ("cut_in", "C", "F", "right")
    assert 30 <= e["t_start"] + 15 <= 50 and e["t_end"] - e["t_start"] == 30
    assert e["duration"] == pytest.approx(3.0)
    # cùng nghĩa bản dựa làn: khoảng cách tâm–tâm dọc theo hướng xe chen (m), không phải khoảng hở cản–cản;
    # lúc vào xe chen còn chéo ~15 độ nên hơi dưới 15 m
    assert 13.5 <= e["gap_at_cut_in"] <= 15.0
    # tốc độ là độ lớn vận tốc: lúc vào xe chen còn thành phần ngang (~2,6 m/s) => hơi trên 10
    assert 10.0 <= e["v_cutter"] <= 10.6 and e["v_follower"] == pytest.approx(10, abs=0.3)
    # cùng nghĩa bản dựa làn: vị trí ngang của xe bị chen trong hệ xe chen => xe chen từ trái cho số âm
    assert e["lateral_offset_initial"] == pytest.approx(-3.5, abs=0.3)
    assert e["follower_is_ego"] is False and e["near_edge"] is False
    assert e["from_lane"] is None and e["to_lane"] is None


def test_cutter_from_right_moves_left():
    # side = hướng xe chen dịch ngang (như bản dựa làn): đến từ bên phải => "left"
    ev = detect(scene(follower(), cutter(y0=-3.5)))
    assert [e["side"] for e in ev] == ["left"]


def test_fragment_cutter_ignored():
    assert detect(scene(follower(), cutter(cat=0))) == []


def test_fragment_follower_ignored():
    assert detect(scene(follower(cat=0), cutter())) == []


def test_follower_changing_lane_is_not_cut_in():
    c = track("C", 15 + 10 * T, 3.5)
    f = track("F", 10 * T, shift(0.0, 3.5, 3.0, 5.0))
    assert detect(scene(f, c)) == []


def test_far_gap_is_not_cut_in():
    assert detect(scene(follower(), cutter(x0=40.0))) == []


def test_slow_follower_is_not_cut_in():
    f = track("F", 1.5 * T, 0.0)
    c = track("C", 6 + 1.5 * T, shift(3.5, 0.0, 3.0, 5.0))
    assert detect(scene(f, c)) == []


def test_perpendicular_crossing_is_not_cut_in():
    c = track("C", 40.0, -20 + 8 * T)
    assert detect(scene(follower(), c)) == []


def test_enter_and_leave_same_side_is_not_cut_in():
    y = shift(3.5, 0.0, 3.0, 3.6) + shift(0.0, 3.5, 3.9, 4.5)
    c = track("C", 15 + 10 * T, y)
    assert detect(scene(follower(), c)) == []


def test_follower_id_av_sets_follower_is_ego():
    ev = detect(scene(follower("AV"), cutter()))
    assert [(e["other_id"], e["follower_is_ego"]) for e in ev] == [("AV", True)]


def test_lane_change_on_curve_is_cut_in():
    w = 10 / 60
    f = track("F", 60 * np.cos(w * T), 60 * np.sin(w * T))
    r = shift(63.5, 60.0, 3.0, 5.0)
    th = w * T + 15 / 60
    c = track("C", r * np.cos(th), r * np.sin(th))
    ev = detect(scene(f, c))
    assert [(e["actor_id"], e["other_id"]) for e in ev] == [("C", "F")]


def test_window_clamped_at_scene_start():
    c = track("C", 15 + 10 * T, shift(3.5, 0.0, 0.0, 1.5))
    ev = detect(scene(follower(), c))
    assert len(ev) == 1
    assert ev[0]["t_start"] == 0 and ev[0]["near_edge"] is True


def test_gappy_track_is_skipped_without_error():
    keep = ~np.isin(FR, [50, 51, 52])
    assert detect(scene(follower(keep=keep), cutter())) == []


def test_ttc_is_inf_when_not_closing():
    ev = detect(scene(follower(), cutter(v=12.0)))
    assert len(ev) == 1 and math.isinf(ev[0]["ttc_at_cut_in"])


def without(**kw):
    return MappingProxyType({**DETECTOR_CFG, **kw})


def test_ok_flicker_inside_path_gives_one_event():
    # frame gia tốc vô lý khi xe chen đã ở trong đường đi không được tạo lần vào mới (R43: một event mỗi lần tiếp cận)
    c = cutter()
    c.loc[c.timestep.between(55, 57), "accel_implausible"] = True
    assert len(detect(scene(follower(), c))) == 1


def test_second_separate_approach_gives_second_event():
    y = shift(3.5, 0.0, 2.0, 3.5) + shift(0.0, 3.5, 5.0, 6.0) + shift(0.0, -3.5, 7.0, 8.5)
    c = track("C", 15 + 10 * T, y)
    ev = detect(scene(follower(), c))
    assert [e["actor_id"] for e in ev] == ["C", "C"] and ev[0]["t_start"] < ev[1]["t_start"]


def test_follower_swerve_rejected_by_path_fit():
    # xe bị chen lạng 1,5 m rồi quay lại: chỉ điều kiện giữ quỹ đạo (CI_SUBJ_DEV) loại ca này
    f = track("F", 10 * T, shift(0.0, -1.5, 1.0, 3.0) + shift(0.0, 1.5, 3.0, 5.0))
    trk = scene(f, cutter())
    assert detect(trk) == []
    assert len(detect_cut_ins_path(trk, without(CI_SUBJ_DEV=1e9))) == 1


def test_follower_sideways_drift_rejected_by_lateral_move():
    # xe bị chen trượt ngang về phía xe chen (heading giữ nguyên): chỉ điều kiện tự dịch ngang (CI_SUBJ_TOW) loại
    f = track("F", 10 * T, -1.0 + 0.45 * T)
    f["heading"] = 0.0
    trk = scene(f, track("C", 15 + 10 * T, 3.5))
    assert detect(trk) == []
    assert len(detect_cut_ins_path(trk, without(CI_SUBJ_TOW=1e9))) == 1


def test_slow_drift_is_detected_once_move_reaches_threshold():
    # xe chen trôi chậm: lúc vừa chạm đường đi chưa dịch đủ max(1 m; 0,8*hw), vài frame sau mới đủ => vẫn là một cut-in
    c = track("C", 15 + 10 * T, shift(2.6, 0.0, 3.0, 7.0))
    assert len(detect(scene(follower(), c))) == 1
