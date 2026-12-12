"""Road-geometry c2 generator: real AV2 OpenDRIVE road network + lane-aligned OpenSCENARIO."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scenariogeneration import xosc

from ..logical import wrap
from ..xosc_gen import ROAD_FILE_NAME, _car, _ped
from .common import background_pedestrians, entity_tracks
from .method_b import STEP, Builder, path_points
from .method_c import (
    JUNCTION_HEADING_DEG,
    PED_EVERY,
    PED_MIN_GAP,
    Network,
    braking_profile,
    distance_trigger,
    lateral_track,
    offroad_start,
    path_profile,
    pos_profile,
    reverse_start,
    timed_path_event,
)

BG_PED_MIN_MOVE = 1.0   # m, người đi bộ nền đi ít hơn quãng này trong cửa sổ thì coi là đứng yên
VEH_EVERY = 0.3         # s: polyline quỹ đạo xe lấn làn (R57)


def build_c2_scenario(
    lg: dict,
    trk,
    mp: dict,
    out: Path,
    *,
    road_file: str = ROAD_FILE_NAME,
) -> dict[str, dict]:
    """Build c2 OpenDRIVE (`road_file`) and `scenario.xosc` in `out`; return repaired scene-world tracks."""
    if lg.get("ego_synthetic") or lg.get("ego_id") is None or lg.get("actor_id") is None:
        raise ValueError("road_geometry c2 requires real Ego and Actor tracks from log.")

    tracks = entity_tracks(lg, trk, repair=True)
    if "Ego" not in tracks or "Actor" not in tracks:
        raise ValueError("Missing Ego or Actor track for road_geometry c2.")

    def log_profile(name: str) -> list[list[float]]:
        return pos_profile(tracks[name])

    net = Network(mp, tracks, extend=True)
    net.write(out / road_file)

    b = Builder()
    kind = lg["event_type"]
    sid = str(lg.get("scenario_id") or "scene")

    def cut_profile(profile, cut):
        """Lệnh tốc độ sau mốc chuyển sang quỹ đạo có mốc thời gian cắt FollowTrajectoryAction (cùng miền dọc): bỏ."""
        if cut is None or profile is None:
            return profile
        t_cut, reverse = cut
        return [p for p in profile if p[0] < t_cut - 1e-6] + ([[t_cut, 0.0]] if reverse else [])

    def place_vehicle(name: str, tr: dict, profile: list[list[float]] | None, v0: float):
        """Đặt xe bám làn; trả (mốc chuyển sang quỹ đạo log có mốc thời gian, có phải lùi) hoặc None."""
        b.ents.add_scenario_object(name, _car(name.lower()))
        full_tr, full_profile, rev, off = tr, profile, reverse_start(tr), offroad_start(tr, mp)
        # bám làn tới lúc bắt đầu lùi / rời làn cùng chiều tới hết log, sau đó theo vị trí log có mốc thời gian
        i_cut = off if off is not None and (rev is None or off < rev) else rev
        cut = None
        if i_cut is not None:
            n = len(tr["t"])
            tr = {k: (v[: i_cut + 1] if isinstance(v, list) and len(v) == n else v) for k, v in tr.items()}
            cut = (tr["t"][-1] - tr["t"][0], i_cut == rev)
            profile = cut_profile(profile, cut)

        lid = net.match(tr["x"][0], tr["y"][0], tr["h"][0])
        seq = []
        if lid is not None:
            r, lane_id, s, off = net.lane_position(tr["x"][0], tr["y"][0], lid,
                                                   {k for _, k in net.lane_sequence(tr)})
            full_roads = net.road_sequence(tr)
            seq = net.route(full_roads) if full_roads else []
            if seq and seq[0][0] is not r:
                seq = [(r, lane_id, s, lane_id)] + [x for x in seq if net.reachable(r.id, x[0].id, 8)]
            if full_roads and (not seq or seq[-1][0] is not full_roads[-1][0]):
                lid = None
            if (
                lid is not None
                and r.junction > 0
                and abs(wrap(tr["h"][0] - r.ref.at(s)[2])) > np.radians(JUNCTION_HEADING_DEG)
            ):
                lid = None

        if lid is not None:
            b.init.add_init_action(name, xosc.TeleportAction(xosc.LanePosition(s, off, lane_id, r.id)))
            # esmini 3.11 segfault khi waypoint cuối của route nằm trên connecting road cụt (junction, không có
            # road sau; gặp ở mép vùng bản đồ đã cắt). Bỏ waypoint đó: xe vẫn vào junction, esmini chọn làn nối.
            wps = list(seq)
            while len(wps) > 1 and wps[-1][0].junction > 0 and not wps[-1][0].succ:
                wps = wps[:-1]
            if len(wps) > 1:
                route = xosc.Route(f"{name}_route")
                # đoạn xe đi trên mỗi road: tới cuối road nếu còn road sau trong log, không thì tới điểm log cuối + 2 m
                def s_out(k, rr):
                    if k + 1 < len(seq):
                        return rr.ref.length
                    return min(rr.ref.project(tr["x"][-1], tr["y"][-1])[0] + 2.0, rr.ref.length)
                for k, (rr, ll, sm, _) in enumerate(wps):
                    if k == 0:
                        ll, sm = net.route_waypoint(r, lane_id, s, s, s_out(0, r))
                        rr = r
                    else:
                        ll, sm = net.route_waypoint(rr, ll, sm, 0.0, s_out(k, rr))
                    route.add_waypoint(xosc.LanePosition(sm, 0, ll, rr.id), xosc.RouteStrategy.shortest)
                b.init.add_init_action(name, xosc.AssignRouteAction(route))
            _, sec0 = r.section_at(s)
            lateral_track(
                b,
                net,
                name,
                tr,
                [x[0] for x in seq] or [r],
                sec0.lanes[-lane_id - 1],
                distance_trigger(name, name, tr),
                profile,
            )
            if i_cut is not None:
                timed_path_event(b, name, full_tr, i_cut)
        else:          # không bám làn: cả quỹ đạo và tốc độ log, không cắt
            cut, tr, profile = None, full_tr, full_profile
            pts = path_points(tr)
            x0, y0, h0 = pts[0] if pts else (tr["x"][0], tr["y"][0], tr["h"][0])
            b.init.add_init_action(name, xosc.TeleportAction(xosc.WorldPosition(x0, y0, 0, h0)))
            if pts:
                b.trajectory(name, pts)

        b.init.add_init_action(name, xosc.AbsoluteSpeedAction(max(v0, 0.0), STEP))
        if profile:
            b.speed_events(name, profile)
        return cut

    ego_profile = log_profile("Ego")
    place_vehicle("Ego", tracks["Ego"], ego_profile, ego_profile[0][1])

    actor = tracks["Actor"]
    if kind == "pedestrian_crossing":
        b.ents.add_scenario_object("Actor", _ped())
        pts = path_points(actor, every=PED_EVERY, min_gap=PED_MIN_GAP, tail=25.0)
        if not pts:
            raise ValueError("Pedestrian track too short for road_geometry c2.")
        prof = path_profile(actor, pts)
        b.init.add_init_action("Actor", xosc.TeleportAction(xosc.WorldPosition(*pts[0][:2], 0, pts[0][2])))
        b.init.add_init_action("Actor", xosc.AbsoluteSpeedAction(prof[0][1], STEP))
        b.trajectory("Actor", pts)
        b.speed_events("Actor", prof, priority=xosc.Priority.parallel)
    elif kind == "hard_braking":
        prof, _ = braking_profile(actor, (0.0, float(lg["duration"])))
        place_vehicle("Actor", actor, prof, prof[0][1])
    elif kind == "oncoming_intrusion":
        # R57: xe lấn làn đi theo quỹ đạo log, không bám làn (esmini không cho route chạy ngược làn)
        b.ents.add_scenario_object("Actor", _car("actor"))
        pts = path_points(actor, every=VEH_EVERY, tail=25.0)
        if not pts:
            raise ValueError("Oncoming actor track too short for road_geometry c2.")
        prof = path_profile(actor, pts)
        b.init.add_init_action("Actor", xosc.TeleportAction(xosc.WorldPosition(*pts[0][:2], 0, pts[0][2])))
        b.init.add_init_action("Actor", xosc.AbsoluteSpeedAction(prof[0][1], STEP))
        b.trajectory("Actor", pts)
        b.speed_events("Actor", prof, priority=xosc.Priority.parallel)
    else:
        actor_profile = log_profile("Actor")
        cut = place_vehicle("Actor", actor, None, actor_profile[0][1])
        b.speed_events("Actor", cut_profile(actor_profile, cut), priority=xosc.Priority.parallel)

    if "Obstacle" in tracks:                       # R58: xe đứng/chậm của cut-out
        prof = log_profile("Obstacle")
        place_vehicle("Obstacle", tracks["Obstacle"], prof, prof[0][1])

    for name, tr in tracks.items():
        if name.startswith("Bg"):
            prof = log_profile(name)
            place_vehicle(name, tr, prof, prof[0][1])

    # người đi bộ nền (R55): chọn sau khi dựng mạng đường để không đổi vùng bản đồ; chỉ để hiển thị
    peds = background_pedestrians(lg, trk, tracks["Ego"], repair=True)
    for name, tr in peds.items():
        b.ents.add_scenario_object(name, _ped())
        moved = float(np.hypot(np.diff(tr["x"]), np.diff(tr["y"])).sum()) if len(tr["x"]) > 1 else 0.0
        pts = path_points(tr, every=PED_EVERY, min_gap=PED_MIN_GAP, tail=10.0) if moved >= BG_PED_MIN_MOVE else None
        if pts:
            prof = path_profile(tr, pts)
            b.init.add_init_action(name, xosc.TeleportAction(xosc.WorldPosition(*pts[0][:2], 0, pts[0][2])))
            b.init.add_init_action(name, xosc.AbsoluteSpeedAction(prof[0][1], STEP))
            b.trajectory(name, pts)
            b.speed_events(name, prof, priority=xosc.Priority.parallel)
        else:
            b.init.add_init_action(name, xosc.TeleportAction(xosc.WorldPosition(tr["x"][0], tr["y"][0], 0, tr["h"][0])))
            b.init.add_init_action(name, xosc.AbsoluteSpeedAction(0.0, STEP))
    tracks.update(peds)

    sc = b.scenario(f"{kind}_{sid[:8]}", float(lg["duration"]), road_file=road_file)
    sc.write_xml(str(out / "scenario.xosc"))
    return tracks
