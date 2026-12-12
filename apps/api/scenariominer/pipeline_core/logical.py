"""Trích tham số kịch bản logic từ một event (port từ notebook 03, cell 4 và 8).

Khác bản gốc: nhận bảng track đã chuẩn hóa trong bộ nhớ thay vì đọc `normalized/<sid>.parquet`,
và ghi cờ `lc_duration_defaulted` khi cut-in không đo được thời gian đổi làn (R26).
"""
import math
from collections.abc import Mapping
from types import MappingProxyType

import numpy as np
import pandas as pd

GENERATOR_CFG = MappingProxyType(dict(
    DT=0.1, PRE=2.0, POST=2.0,     # lấy thêm 2 s trước/sau sự kiện
    LAST_FRAME=109,
    LANE_W=3.5, ROAD_LEN=1500.0, S0=100.0,
    SIM_STEP=0.05,
    MAX_ACCEL_ABS=8.0,             # gia tốc hợp lý tối đa (Punzo et al. qua arXiv 2308.13839); vượt => nhiễu
    SWEEP=(0.8, 1.0, 1.2),         # hệ số quét tham số => khoảng đề xuất min/max
    ESMINI_TIMEOUT_S=120,
    TTC_SERIOUS=1.5,               # FHWA SSAM: xung đột khi TTC <= 1,5 s
    TTC_SLIGHT=3.0,                # 1,5-3 s: xung đột nhẹ
    BRAKE_VERY_HARD=5.0,           # m/s², tag phanh_rat_gap (notebook 03 cell 18)
    VEH_LEN=4.5, VEH_WID=1.8, PED_SIZE=0.6,   # kích thước hộp bao mặc định (AV2 MF không có kích thước)
    MAX_BG_ACTORS=5, BG_MIN_LON=-45.0, BG_MAX_LON=95.0, BG_MAX_LAT=8.0, BG_MIN_GAP=6.5,
    OBSTACLE_STILL_V=1.0,          # m/s: Obstacle cut-out (R58) chạy chậm hơn thì coi là đứng yên trước khi quan sát
    VEH_PATH_MIN_M=25.0,           # xe đi theo quỹ đạo (R57): đường tối thiểu, kéo dài thêm
    VEH_PATH_MARGIN_M=20.0,
))


def _speed_profile(track: pd.DataFrame, f0: int, f1: int) -> list[list[float]]:
    kn = track.iloc[::10]
    prof = [[round((int(i) - f0) / 10, 2), round(float(max(v, 0.0)), 2)] for i, v in zip(kn.index, kn.speed_rep)]
    end_t = round((f1 - f0) / 10, 2)
    if not prof:
        return [[0.0, 0.0], [end_t, 0.0]]
    if prof[-1][0] < end_t:
        prof.append([end_t, round(float(max(track.speed_rep.iloc[-1], 0.0)), 2)])
    return prof


def extract_background_actors(
    trk: pd.DataFrame,
    f0: int,
    f1: int,
    origin: np.ndarray,
    h0: float,
    exclude_ids: set,
    ego_lane: int,
    occupied: list[tuple[int, float]],
    cfg=GENERATOR_CFG,
    max_count: int | None = None,
) -> list[dict]:
    """Trích tối đa `max_count` xe nền có thật từ log trong cửa sổ [f0, f1] (R43)."""
    limit = cfg["MAX_BG_ACTORS"] if max_count is None else max_count
    if limit <= 0 or trk is None or trk.empty:
        return []
    lane_w = cfg["LANE_W"]
    lane_centers = {-1: -0.5 * lane_w, -2: -1.5 * lane_w}
    ego_y = lane_centers[ego_lane]
    at_f0 = trk[trk.timestep == f0]
    candidates = []
    for tid, group in at_f0.groupby("track_id"):
        if tid in exclude_ids:
            continue
        r = group.iloc[0]
        if r.object_type not in ("vehicle", "bus"):
            continue
        if abs(wrap(float(r.heading) - h0)) > np.radians(45.0):
            continue
        lon, lat = to_frame([[r.x, r.y]], origin, h0)[0]
        if not (cfg["BG_MIN_LON"] <= lon <= cfg["BG_MAX_LON"] and abs(lat) <= cfg["BG_MAX_LAT"]):
            continue
        abs_y = ego_y + float(lat)
        lane = min(lane_centers, key=lambda lid: abs(abs_y - lane_centers[lid]))
        candidates.append((math.hypot(float(lon), float(lat)), tid, lane, float(lon), int(r.category)))
    candidates.sort(key=lambda item: item[0])

    placed = list(occupied)
    out = []
    for _, tid, lane, lon, category in candidates:
        if len(out) >= limit:
            break
        if any(occ_lane == lane and abs(lon - occ_s) < cfg["BG_MIN_GAP"] for occ_lane, occ_s in placed):
            continue
        bg_trk = series(trk, tid, f0, f1)
        if bg_trk.empty or (category == 0 and len(bg_trk) < 5):
            continue
        v0 = round(float(max(bg_trk.speed_rep.iloc[0], 0.0)), 3)
        out.append({
            "name": f"Bg{len(out) + 1}",
            "track_id": str(tid),
            "lane": int(lane),
            "s_offset": round(lon, 3),
            "v0": v0,
            "speed_profile": _speed_profile(bg_trk, f0, f1),
        })
        placed.append((lane, lon))
    return out


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def to_frame(xy, origin, h0):
    d = np.asarray(xy, float) - origin
    c, s = np.cos(h0), np.sin(h0)
    return np.c_[d[:, 0] * c + d[:, 1] * s, -d[:, 0] * s + d[:, 1] * c]


def series(trk, tid, f0, f1):
    return trk[(trk.track_id == tid) & trk.timestep.between(f0, f1)].set_index("timestep").sort_index()


def _present(v) -> bool:
    return v is not None and not (isinstance(v, float) and math.isnan(v))


def plausibility(ev: Mapping, cfg=GENERATOR_CFG) -> list[str]:
    flags = []
    if ev["event_type"] == "hard_braking" and _present(ev.get("min_accel")) and ev["min_accel"] < -cfg["MAX_ACCEL_ABS"]:
        flags.append("accel_implausible")
    return flags


def extract_logical(ev: Mapping, trk: pd.DataFrame, cfg=GENERATOR_CFG) -> dict:
    """`ev`: event dict của detector (đã có `event_id`); `trk`: bảng track đã chuẩn hóa của scene."""
    t_start, t_end = int(ev["t_start"]), int(ev["t_end"])
    f0 = max(int(t_start - cfg["PRE"] * 10), 0)
    f1 = min(int(t_end + cfg["POST"] * 10), cfg["LAST_FRAME"])
    a_trk = series(trk, ev["actor_id"], f0, f1)
    f0, f1 = max(f0, int(a_trk.index.min())), min(f1, int(a_trk.index.max()))
    p = dict(event_id=ev["event_id"], scenario_id=ev["scenario_id"], event_type=ev["event_type"], city=ev.get("city"),
             actor_id=ev["actor_id"], f0=f0, f1=f1, duration=(f1 - f0) / 10)
    for k in ["severity", "near_edge", "ttc_at_cut_in"]:
        if _present(ev.get(k)):
            p[k] = ev[k]
    # R54/R26a: ego là xe bị ảnh hưởng do detector ghi ở `other_id` (xe thật trong log). Không còn ego minh họa:
    # thiếu `other_id` là event không hợp lệ, báo lỗi để pipeline không tự đặt xe giả.
    ego_id = ev.get("other_id")
    if not _present(ego_id):
        raise ValueError("Event thiếu xe bị ảnh hưởng (other_id); không dựng ego minh họa.")
    p["ego_id"] = ego_id
    p["ego_synthetic"] = False        # giữ khóa cho phần đọc logical.json (scenario cũ có thể là true)
    e_trk = series(trk, ego_id, f0, f1)
    if e_trk.empty:
        raise ValueError("Xe bị ảnh hưởng không có mặt trong cửa sổ sự kiện.")
    f0, f1 = max(f0, int(e_trk.index.min())), min(f1, int(e_trk.index.max()))
    o_trk = None
    if ev["event_type"] == "cut_out":
        # R58: Obstacle (xe đứng/chậm phía trước). Track bắt đầu sau đầu cửa sổ: đang chạy thì cắt cửa sổ theo đầu
        # track, đứng yên thì giữ cửa sổ và đặt Obstacle tại vị trí quan sát đầu tiên.
        o_id = ev.get("obstacle_id")
        if not _present(o_id):
            raise ValueError("Cut-out thiếu xe đứng/chậm phía trước (obstacle_id).")
        o_trk = series(trk, o_id, 0, cfg["LAST_FRAME"])
        if o_trk.empty:
            raise ValueError("Xe đứng/chậm phía trước không có trong log.")
        o_first, o_last = int(o_trk.index.min()), int(o_trk.index.max())
        if o_first > f0 and float(o_trk.speed_rep.iloc[0]) > cfg["OBSTACLE_STILL_V"]:
            f0 = o_first
        f1 = min(f1, o_last)
        if f0 > t_start or f1 < t_end:
            raise ValueError("Xe đứng/chậm phía trước không có mặt trong cửa sổ sự kiện.")
        p["obstacle_id"] = str(o_id)
    p.update(f0=f0, f1=f1, duration=(f1 - f0) / 10)
    a_trk = a_trk.loc[f0:f1]
    e_trk = e_trk.loc[f0:f1]
    h0 = e_trk.heading.iloc[0]
    o = e_trk[["x", "y"]].values[0]
    a_fix = to_frame(a_trk[["x", "y"]].values, o, h0)    # khung cố định: gốc và hướng ego lúc t = 0
    rel = a_fix - to_frame(e_trk[["x", "y"]].values, o, h0)
    p.update(ego_v0=float(e_trk.speed_rep.iloc[0]), ego_v1=float(e_trk.speed_rep.iloc[-1]))
    kn = e_trk.iloc[::10]
    p["ego_profile"] = [[round((i - f0) / 10, 2), round(float(max(v, 0)), 2)] for i, v in zip(kn.index, kn.speed_rep)]
    if p["ego_profile"][-1][0] < (f1 - f0) / 10:
        p["ego_profile"].append([(f1 - f0) / 10, round(float(max(e_trk.speed_rep.iloc[-1], 0)), 2)])
    p["log_rel"] = rel.round(3).tolist()            # quỹ đạo actor so với ego trong log (để đo RMSE)
    p["log_t"] = ((a_trk.index.values - f0) / 10).round(2).tolist()
    p.update(gap0=float(rel[0, 0]), lat0=float(rel[0, 1]),
             actor_v0=float(a_trk.speed_rep.iloc[0]), actor_v1=float(a_trk.speed_rep.iloc[-1]),
             t_event=(t_start - f0) / 10, event_dur=(t_end - t_start + 1) / 10)
    ref_h = e_trk.heading.values
    p["heading_change_deg"] = float(abs(np.degrees(wrap(ref_h[-1] - ref_h[0]))))
    p["curved"] = p["heading_change_deg"] > 15          # mẫu dùng đường thẳng => ca đường cong/nút giao tái hiện kém
    kn = a_trk.iloc[::10]
    p["actor_profile"] = [[round((i - f0) / 10, 2), round(float(max(v, 0)), 2)] for i, v in zip(kn.index, kn.speed_rep)]
    if p["actor_profile"][-1][0] < (f1 - f0) / 10:
        p["actor_profile"].append([(f1 - f0) / 10, round(float(max(a_trk.speed_rep.iloc[-1], 0)), 2)])
    if ev["event_type"] in ("cut_in", "cut_out"):
        lat = rel[:, 1]
        d = lat[-1] - lat[0]
        if abs(d) > 0.5:
            frac = (lat - lat[0]) / d
            i10 = int(np.argmax(frac >= 0.1))
            i90 = int(np.argmax(frac >= 0.9))
            p["lc_start"] = i10 / 10
            p["lc_duration"] = max((i90 - i10) / 10, 1.0)
            p["lc_duration_defaulted"] = False
        else:
            # Bản gốc điền mặc định (lc_start = t_event, 3 s). Giữ để tương thích nhưng đánh dấu: không phải số đo.
            p["lc_start"] = p["t_event"]
            p["lc_duration"] = 3.0
            p["lc_duration_defaulted"] = True
    if ev["event_type"] == "hard_braking":
        v_s = float(a_trk.speed_rep.loc[t_start])
        v_e = float(max(a_trk.speed_rep.loc[t_end], 0.0))
        p.update(brake_v_start=v_s, brake_v_end=v_e, brake_decel=(v_s - v_e) / max(p["event_dur"], 0.1))
    if ev["event_type"] == "pedestrian_crossing":
        p["ped_v"] = float(a_trk.speed_rep.loc[t_start:t_end].mean())
        p["ped_dir"] = float(np.sign(rel[-1, 1] - rel[0, 1]) or 1.0)
        # R42: đường đi thật của người đi bộ, cùng mốc với actor_profile, trong khung cố định của ego lúc t = 0.
        idx = list(range(0, len(a_fix), 10))
        if idx[-1] != len(a_fix) - 1:
            idx.append(len(a_fix) - 1)
        p["actor_path"] = [[p["log_t"][i], round(float(a_fix[i, 0]), 3), round(float(a_fix[i, 1]), 3)] for i in idx]
    if ev["event_type"] == "oncoming_intrusion":
        # R57: xe lấn làn đi theo quỹ đạo log (khung cố định của ego lúc t = 0), mỗi 0,3 s
        p["intrusion_depth"] = float(ev["intrusion_depth"])
        idx = list(range(0, len(a_fix), 3))
        if idx[-1] != len(a_fix) - 1:
            idx.append(len(a_fix) - 1)
        p["actor_path"] = [[p["log_t"][i], round(float(a_fix[i, 0]), 3), round(float(a_fix[i, 1]), 3)] for i in idx]
    if ev["event_type"] == "cut_out":
        # R58: Actor tách sang trái (ngang tăng) => ego làn -2, Actor sang -1; sang phải => ego -1, Actor sang -2
        p["exit_side"] = "left" if rel[-1, 1] - rel[0, 1] > 0 else "right"
        o_seg = o_trk.loc[f0:f1]
        o_fix = to_frame(o_seg[["x", "y"]].values[:1], o, h0)[0]
        p.update(obstacle_gap0=float(o_fix[0]), obstacle_lat0=float(o_fix[1]),
                 obstacle_v0=float(max(o_seg.speed_rep.iloc[0], 0.0)),
                 obstacle_t0=round((int(o_seg.index[0]) - f0) / 10, 2))
        prof = _speed_profile(o_seg, f0, f1)
        if prof[0][0] > 0:                              # đứng yên trước khi được quan sát
            prof = [[0.0, prof[0][1]]] + prof
        p["obstacle_profile"] = prof
    if ev["event_type"] == "cut_in":
        ego_lane = -2 if p["lat0"] > 0 else -1
    elif ev["event_type"] == "cut_out":
        ego_lane = -2 if p["exit_side"] == "left" else -1
    else:
        ego_lane = -1
    occupied = [(ego_lane, 0.0)]
    if ev["event_type"] == "cut_in":
        occupied.append((-1 if p["lat0"] > 0 else -2, float(p["gap0"])))
    elif ev["event_type"] == "hard_braking":
        occupied.append((-1, float(p["gap0"])))
    elif ev["event_type"] == "cut_out":
        occupied += [(ego_lane, float(p["gap0"])), (ego_lane, float(p["obstacle_gap0"]))]
    bg_origin = e_trk[["x", "y"]].values[0]
    exclude = {ev["actor_id"], ego_id} | ({p["obstacle_id"]} if "obstacle_id" in p else set())
    p["background_actors"] = extract_background_actors(
        trk, f0, f1, bg_origin, float(h0), exclude, ego_lane, occupied, cfg=cfg,
    )
    return p
