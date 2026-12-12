"""Sinh OpenSCENARIO `.xosc` và đường thẳng `.xodr` (port từ notebook 03, cell 10).

Argoverse map ≠ OpenDRIVE: mẫu dùng đường thẳng 2 làn/chiều + `LanePosition`/`WorldPosition`.
"""
from pathlib import Path

import numpy as np
from scenariogeneration import xodr, xosc

from .logical import GENERATOR_CFG

ROAD_FILE_NAME = "straight_road.xodr"


def road(cfg=GENERATOR_CFG):
    r = xodr.create_road(xodr.Line(cfg["ROAD_LEN"]), id=0, left_lanes=2, right_lanes=2, lane_width=cfg["LANE_W"])
    o = xodr.OpenDrive("straight_road")
    o.add_road(r)
    o.adjust_roads_and_lanes()
    return o


def write_road(directory: Path, cfg=GENERATOR_CFG) -> Path:
    path = directory / ROAD_FILE_NAME
    road(cfg).write_xml(str(path))
    return path


def lane_y(lane, cfg=GENERATOR_CFG):  # tâm làn theo trục y (đường thẳng dọc trục x)
    return (lane + 0.5) * cfg["LANE_W"] if lane < 0 else (lane - 0.5) * cfg["LANE_W"]


def _car(name):
    bb = xosc.BoundingBox(1.8, 4.5, 1.5, 1.4, 0, 0.75)
    fa = xosc.Axle(0.5, 0.8, 1.68, 2.8, 0.4)
    ra = xosc.Axle(0.0, 0.8, 1.68, 0, 0.4)
    return xosc.Vehicle(name, xosc.VehicleCategory.car, bb, fa, ra, 69, 10, 10)


def _ped():
    return xosc.Pedestrian("ped", 75, xosc.PedestrianCategory.pedestrian, xosc.BoundingBox(0.5, 0.5, 1.8, 0, 0, 0.9))


PED_PATH_MIN_M = 25.0
PED_PATH_MARGIN_M = 5.0


def ped_path_length(profile, scale=1.0):
    """Độ dài đường băng qua: tối thiểu 25 m, đủ cho quãng đi theo `actor_profile` cộng 5 m (R41)."""
    walked = sum((tb - ta) * (va + vb) / 2 for (ta, va), (tb, vb) in zip(profile[:-1], profile[1:]))
    return max(PED_PATH_MIN_M, walked * scale + PED_PATH_MARGIN_M)


PED_VERTEX_MIN_M = 1.0   # ScenarioRunner bỏ waypoint của người đi bộ khi còn cách < 1 m


PED_ROUND_MIN_DEG = 5.0  # góc gấp nhỏ hơn thì giữ đỉnh
PED_ARC_STEP_M = 0.2     # cung bo: điểm cách nhau tối đa 0,2 m
PED_ARC_STEP_DEG = 10.0  # và hướng đổi tối đa 10° mỗi điểm


def round_corners(pts):
    """Thay mỗi đỉnh gấp bằng cung tròn tiếp xúc hai đoạn kề (R42).

    Đoạn tiếp tuyến bằng nửa đoạn ngắn hơn trong hai đoạn kề: bo nhiều nhất mà hai cung liền nhau
    không chồng lên nhau. Điểm đầu và điểm cuối giữ nguyên.
    """
    out = [pts[0]]

    def add(pt):
        if np.hypot(*(pt - out[-1])) > 1e-6:      # hai cung liền nhau có thể chung điểm nối
            out.append(pt)

    for a, b, c in zip(pts[:-2], pts[1:-1], pts[2:]):
        la, lc = float(np.hypot(*(b - a))), float(np.hypot(*(c - b)))
        u, w = (b - a) / la, (c - b) / lc
        turn = float(np.arctan2(u[0] * w[1] - u[1] * w[0], u @ w))
        if abs(turn) < np.radians(PED_ROUND_MIN_DEG):
            add(b)
            continue
        d = 0.5 * min(la, lc)
        r = d / np.tan(abs(turn) / 2)
        p0 = b - u * d
        center = p0 + np.sign(turn) * r * np.array([-u[1], u[0]])
        k = max(2, int(np.ceil(r * abs(turn) / PED_ARC_STEP_M)), int(np.ceil(np.degrees(abs(turn)) / PED_ARC_STEP_DEG)))
        for phi in np.linspace(0.0, turn, k + 1):
            cs, sn = np.cos(phi), np.sin(phi)
            v = p0 - center
            add(center + np.array([cs * v[0] - sn * v[1], sn * v[0] + cs * v[1]]))
    add(pts[-1])
    return out


def ped_polyline(q, cfg=GENERATOR_CFG):
    """Các điểm (x, y, h) của đường người đi bộ trên mẫu đường thẳng.

    R42: lấy `actor_path` của log (khung cố định của ego lúc t = 0, gốc đặt tại vị trí đầu của ego),
    bỏ điểm cách điểm giữ trước < 1 m, bo tròn các góc gấp, kéo dài đoạn cuối để không hết đường
    trước khi kịch bản dừng. Không có hoặc chưa đủ 2 điểm thì dùng đường vuông góc của R41.
    """
    s0, y_ego = cfg["S0"], lane_y(-1, cfg)
    x_p, y_p = s0 + q["gap0"], y_ego + q["lat0"]
    need = ped_path_length(q["actor_profile"], q.get("actor_scale", 1.0))
    pts = [np.array([x_p, y_p])]
    for _, x, y in q.get("actor_path") or []:
        pt = np.array([s0 + x, y_ego + y])
        if np.hypot(*(pt - pts[-1])) >= PED_VERTEX_MIN_M:
            pts.append(pt)
    if len(pts) < 2:
        pts.append(pts[0] + [0.0, q["ped_dir"] * need])
    else:
        pts = round_corners(pts)
        length = sum(float(np.hypot(*(b - a))) for a, b in zip(pts[:-1], pts[1:]))
        last = pts[-1] - pts[-2]
        extra = max(need - length, PED_PATH_MARGIN_M)
        pts.append(pts[-1] + last / np.hypot(*last) * extra)
    heads = [float(np.arctan2(b[1] - a[1], b[0] - a[0])) for a, b in zip(pts[:-1], pts[1:])]
    heads.append(heads[-1])
    return [(float(pt[0]), float(pt[1]), hd) for pt, hd in zip(pts, heads)]


def vehicle_polyline(q, cfg=GENERATOR_CFG):
    """Các điểm (x, y, h) của xe đi theo quỹ đạo log trên mẫu đường thẳng (R57, xe ngược chiều lấn làn).

    `actor_path` (khung cố định của ego lúc t = 0) đặt lên đường thẳng như người đi bộ R42: bỏ điểm cách điểm giữ
    trước < 1 m, kéo dài đoạn cuối để xe không hết đường trước khi kịch bản dừng.
    """
    s0, y_ego = cfg["S0"], lane_y(-1, cfg)
    pts = [np.array([s0 + q["gap0"], y_ego + q["lat0"]])]
    for _, x, y in q.get("actor_path") or []:
        pt = np.array([s0 + x, y_ego + y])
        if np.hypot(*(pt - pts[-1])) >= PED_VERTEX_MIN_M:
            pts.append(pt)
    if len(pts) < 2:
        raise ValueError("actor_path: quỹ đạo xe quá ngắn để sinh kịch bản.")
    need = max(cfg["VEH_PATH_MIN_M"], ped_path_length(q["actor_profile"], q.get("actor_scale", 1.0)))
    length = sum(float(np.hypot(*(b - a))) for a, b in zip(pts[:-1], pts[1:]))
    last = pts[-1] - pts[-2]
    pts.append(pts[-1] + last / np.hypot(*last) * max(need - length, cfg["VEH_PATH_MARGIN_M"]))
    heads = [float(np.arctan2(b[1] - a[1], b[0] - a[0])) for a, b in zip(pts[:-1], pts[1:])]
    heads.append(heads[-1])
    return [(float(pt[0]), float(pt[1]), hd) for pt, hd in zip(pts, heads)]


def sim_trigger(name, t):
    return xosc.ValueTrigger(name, 0, xosc.ConditionEdge.none, xosc.SimulationTimeCondition(t, xosc.Rule.greaterThan))


def build_xosc(p, cfg=GENERATOR_CFG, road_file: str = ROAD_FILE_NAME):
    """`p`: bản ghi kịch bản logic từ `extract_logical`."""
    q = dict(p)
    duration = q["duration"]
    step = xosc.TransitionDynamics(xosc.DynamicsShapes.step, xosc.DynamicsDimension.time, 0)

    def lin(d):
        return xosc.TransitionDynamics(xosc.DynamicsShapes.linear, xosc.DynamicsDimension.time, max(d, 0.1))

    ents = xosc.Entities()
    init = xosc.Init()
    sb_events = []
    ents.add_scenario_object("Ego", _car("ego"))
    s0 = cfg["S0"]
    if q["event_type"] == "cut_in":
        left = q["lat0"] > 0
        ego_lane, tgt_lane = (-2, -1) if left else (-1, -2)
        ents.add_scenario_object("Actor", _car("actor"))
        init.add_init_action("Ego", xosc.TeleportAction(xosc.LanePosition(s0, 0, ego_lane, 0)))
        init.add_init_action("Actor", xosc.TeleportAction(xosc.LanePosition(s0 + q["gap0"], 0, tgt_lane, 0)))
        init.add_init_action("Ego", xosc.AbsoluteSpeedAction(q["ego_v0"], step))
        init.add_init_action("Actor", xosc.AbsoluteSpeedAction(q["actor_v0"], step))
        e = xosc.Event("cut_in", xosc.Priority.override)
        e.add_trigger(sim_trigger("t_lc", q["lc_start"]))
        e.add_action("lane_change", xosc.AbsoluteLaneChangeAction(ego_lane, xosc.TransitionDynamics(
            xosc.DynamicsShapes.sinusoidal, xosc.DynamicsDimension.time, q["lc_duration"])))
        sb_events.append(("Actor", e))
        for k, ((ta, _), (tb, vb)) in enumerate(zip(q["actor_profile"][:-1], q["actor_profile"][1:])):
            ev_k = xosc.Event(f"act_v{k}", xosc.Priority.parallel)
            ev_k.add_trigger(sim_trigger(f"t_act{k}", ta + 0.01))
            ev_k.add_action(f"act_v{k}", xosc.AbsoluteSpeedAction(vb * q.get("actor_scale", 1.0), lin(tb - ta)))
            sb_events.append(("Actor", ev_k))
    elif q["event_type"] == "cut_out":
        # R58: Actor cùng làn ego tách ra, lộ Obstacle đứng/chậm ở làn ego
        left = q["exit_side"] == "left"
        ego_lane, tgt_lane = (-2, -1) if left else (-1, -2)
        ents.add_scenario_object("Actor", _car("actor"))
        ents.add_scenario_object("Obstacle", _car("obstacle"))
        init.add_init_action("Ego", xosc.TeleportAction(xosc.LanePosition(s0, 0, ego_lane, 0)))
        init.add_init_action("Actor", xosc.TeleportAction(xosc.LanePosition(s0 + q["gap0"], 0, ego_lane, 0)))
        init.add_init_action("Obstacle", xosc.TeleportAction(
            xosc.LanePosition(s0 + q["obstacle_gap0"], 0, ego_lane, 0)))
        init.add_init_action("Ego", xosc.AbsoluteSpeedAction(q["ego_v0"], step))
        init.add_init_action("Actor", xosc.AbsoluteSpeedAction(q["actor_v0"], step))
        init.add_init_action("Obstacle", xosc.AbsoluteSpeedAction(q["obstacle_profile"][0][1], step))
        e = xosc.Event("cut_out", xosc.Priority.override)
        e.add_trigger(sim_trigger("t_lc", q["lc_start"]))
        e.add_action("lane_change", xosc.AbsoluteLaneChangeAction(tgt_lane, xosc.TransitionDynamics(
            xosc.DynamicsShapes.sinusoidal, xosc.DynamicsDimension.time, q["lc_duration"])))
        sb_events.append(("Actor", e))
        for k, ((ta, _), (tb, vb)) in enumerate(zip(q["actor_profile"][:-1], q["actor_profile"][1:])):
            ev_k = xosc.Event(f"act_v{k}", xosc.Priority.parallel)
            ev_k.add_trigger(sim_trigger(f"t_act{k}", ta + 0.01))
            ev_k.add_action(f"act_v{k}", xosc.AbsoluteSpeedAction(vb * q.get("actor_scale", 1.0), lin(tb - ta)))
            sb_events.append(("Actor", ev_k))
        for k, ((ta, _), (tb, vb)) in enumerate(zip(q["obstacle_profile"][:-1], q["obstacle_profile"][1:])):
            ev_k = xosc.Event(f"obs_v{k}", xosc.Priority.override)
            ev_k.add_trigger(sim_trigger(f"t_obs{k}", ta + 0.01))
            ev_k.add_action(f"obs_v{k}", xosc.AbsoluteSpeedAction(max(vb, 0.0), lin(tb - ta)))
            sb_events.append(("Obstacle", ev_k))
    elif q["event_type"] == "oncoming_intrusion":
        # R57: xe lấn làn đi theo quỹ đạo log, tốc độ theo actor_profile (như người đi bộ R42)
        ents.add_scenario_object("Actor", _car("actor"))
        path = vehicle_polyline(q, cfg)
        scale = q.get("actor_scale", 1.0)
        init.add_init_action("Ego", xosc.TeleportAction(xosc.LanePosition(s0, 0, -1, 0)))
        init.add_init_action("Ego", xosc.AbsoluteSpeedAction(q["ego_v0"], step))
        init.add_init_action("Actor", xosc.TeleportAction(xosc.WorldPosition(*path[0][:2], 0, path[0][2])))
        init.add_init_action("Actor", xosc.AbsoluteSpeedAction(q["actor_v0"] * scale, step))
        traj = xosc.Trajectory("actor_path", False)
        traj.add_shape(xosc.Polyline([], [xosc.WorldPosition(x, y, 0, hd) for x, y, hd in path]))
        e = xosc.Event("intrude", xosc.Priority.override)
        e.add_trigger(sim_trigger("t_intrude", 0.0))
        e.add_action("actor_path", xosc.FollowTrajectoryAction(traj, xosc.FollowingMode.position))
        sb_events.append(("Actor", e))
        prof = q["actor_profile"]
        for k, ((ta, _), (tb, vb)) in enumerate(zip(prof[:-1], prof[1:])):
            ev_k = xosc.Event(f"act_v{k}", xosc.Priority.parallel)
            ev_k.add_trigger(sim_trigger(f"t_act{k}", ta + 0.01))
            ev_k.add_action(f"act_v{k}", xosc.AbsoluteSpeedAction(vb * scale, lin(tb - ta)))
            sb_events.append(("Actor", ev_k))
    elif q["event_type"] == "hard_braking":
        ents.add_scenario_object("Actor", _car("lead"))
        init.add_init_action("Ego", xosc.TeleportAction(xosc.LanePosition(s0, 0, -1, 0)))
        init.add_init_action("Actor", xosc.TeleportAction(xosc.LanePosition(s0 + q["gap0"], 0, -1, 0)))
        init.add_init_action("Ego", xosc.AbsoluteSpeedAction(q["ego_v0"], step))
        init.add_init_action("Actor", xosc.AbsoluteSpeedAction(q["actor_v0"], step))
        # 3 pha: (1) tiến tới tốc độ đầu phanh, (2) phanh với gia tốc brake_decel, (3) về tốc độ cuối cửa sổ
        e1 = xosc.Event("pre", xosc.Priority.override)
        e1.add_trigger(sim_trigger("t_pre", 0.05))
        e1.add_action("pre_v", xosc.AbsoluteSpeedAction(q["brake_v_start"], lin(q["t_event"])))
        v_after = max(q["brake_v_start"] - q["brake_decel"] * q["event_dur"], 0.0)
        e2 = xosc.Event("brake", xosc.Priority.override)
        e2.add_trigger(sim_trigger("t_brake", q["t_event"]))
        e2.add_action("brake", xosc.AbsoluteSpeedAction(v_after, xosc.TransitionDynamics(
            xosc.DynamicsShapes.linear, xosc.DynamicsDimension.rate, max(q["brake_decel"], 0.5))))
        t3 = q["t_event"] + q["event_dur"]
        e3 = xosc.Event("post", xosc.Priority.override)
        e3.add_trigger(sim_trigger("t_post", t3))
        e3.add_action("post_v", xosc.AbsoluteSpeedAction(max(q["actor_v1"], 0.0), lin(duration - t3)))
        sb_events += [("Actor", e1), ("Actor", e2), ("Actor", e3)]
    else:
        ents.add_scenario_object("Actor", _ped())
        path = ped_polyline(q, cfg)
        init.add_init_action("Ego", xosc.TeleportAction(xosc.LanePosition(s0, 0, -1, 0)))
        init.add_init_action("Ego", xosc.AbsoluteSpeedAction(q["ego_v0"], step))
        init.add_init_action("Actor", xosc.TeleportAction(xosc.WorldPosition(*path[0][:2], 0, path[0][2])))
        # R41: người đi bộ đi từ t = 0 như log. Có tốc độ mà chưa có đường đi thì esmini cho đi dọc làn,
        # nên đường đi chạy ngay từ đầu và tốc độ bám actor_profile như xe. R42: đường đi theo log.
        scale = q.get("actor_scale", 1.0)
        prof = q["actor_profile"]
        init.add_init_action("Actor", xosc.AbsoluteSpeedAction(q["actor_v0"] * scale, step))
        traj = xosc.Trajectory("ped_path", False)
        traj.add_shape(xosc.Polyline([], [xosc.WorldPosition(x, y, 0, hd) for x, y, hd in path]))
        e = xosc.Event("walk", xosc.Priority.override)
        e.add_trigger(sim_trigger("t_walk", 0.0))
        e.add_action("walk_path", xosc.FollowTrajectoryAction(traj, xosc.FollowingMode.position))
        sb_events.append(("Actor", e))
        for k, ((ta, _), (tb, vb)) in enumerate(zip(prof[:-1], prof[1:])):
            ev_k = xosc.Event(f"ped_v{k}", xosc.Priority.parallel)
            ev_k.add_trigger(sim_trigger(f"t_ped{k}", ta + 0.01))
            ev_k.add_action(f"ped_v{k}", xosc.AbsoluteSpeedAction(vb * scale, lin(tb - ta)))
            sb_events.append(("Actor", ev_k))
    prof = q["ego_profile"]
    for k in range(len(prof) - 1):
        (ta, _), (tb, vb) = prof[k], prof[k + 1]
        e = xosc.Event(f"ego_v{k}", xosc.Priority.override)
        e.add_trigger(sim_trigger(f"t_ego{k}", ta + 0.01))
        e.add_action(f"ego_v{k}", xosc.AbsoluteSpeedAction(vb * q.get("ego_scale", 1.0), lin(tb - ta)))
        sb_events.append(("Ego", e))
    for bg in q.get("background_actors") or []:
        name = bg["name"]
        ents.add_scenario_object(name, _car(name.lower()))
        init.add_init_action(name, xosc.TeleportAction(xosc.LanePosition(s0 + float(bg["s_offset"]), 0, int(bg["lane"]), 0)))
        init.add_init_action(name, xosc.AbsoluteSpeedAction(max(float(bg["v0"]), 0.0), step))
        bg_prof = bg.get("speed_profile") or []
        for k in range(len(bg_prof) - 1):
            (ta, _), (tb, vb) = bg_prof[k], bg_prof[k + 1]
            e = xosc.Event(f"{name.lower()}_v{k}", xosc.Priority.override)
            e.add_trigger(sim_trigger(f"t_{name.lower()}{k}", ta + 0.01))
            e.add_action(f"{name.lower()}_v{k}", xosc.AbsoluteSpeedAction(max(float(vb), 0.0), lin(tb - ta)))
            sb_events.append((name, e))
    stop = xosc.ValueTrigger("stop", 0, xosc.ConditionEdge.none,
                             xosc.SimulationTimeCondition(duration, xosc.Rule.greaterThan), "stop")
    sb = xosc.StoryBoard(init, stop)
    for i, (who, e) in enumerate(sb_events):
        m = xosc.Maneuver(f"m{i}")
        m.add_event(e)
        sb.add_maneuver(m, who)
    params = xosc.ParameterDeclarations()
    return xosc.Scenario(f"{q['event_type']}_{q['event_id']}", "ScenarioMiner ADAS-24", params, ents, sb,
                         xosc.RoadNetwork(roadfile=road_file), xosc.Catalog())
