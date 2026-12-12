"""Hướng B: một road OpenDRIVE bám đường đi của ego trong log.

- Đường tham chiếu = đường đi ego (làm mượt) dời sang mép trái của các làn cùng chiều; số làn và
  độ rộng làn lấy từ bản đồ AV2 tại vị trí ego lúc t = 0, nới thêm nếu có xe cùng chiều nằm ngoài.
- Xe cùng chiều nằm trên đường: `LanePosition` (s, lane, offset) + tốc độ theo profile 1 s như hiện nay;
  cut-in dùng `AbsoluteLaneChangeAction` với thời điểm/thời lượng đo trên toạ độ Frenet (s, t).
- Đối tượng cắt ngang (lệch hướng > 35° hoặc nằm ngoài đường) và người đi bộ: `FollowTrajectoryAction`
  theo đường đi log (toạ độ thế giới), tốc độ vẫn theo profile, như R42.
Tham số hoá (gap, tốc độ, thời gian đổi làn, phanh) giữ nguyên dạng nên vẫn sinh biến thể được.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from scenariogeneration import xosc

from scenariominer.pipeline_core.logical import _speed_profile, series, wrap
from scenariominer.pipeline_core.xosc_gen import _car, _ped, round_corners, sim_trigger

from .common import (
    OUT_DIR,
    SAME_DIR_DEG,
    RefLine,
    ego_reference,
    entity_tracks,
    extend,
    lane_info,
    load_cases,
    load_scene,
    logical_for,
    map_payload,
    metrics,
    simulate,
    smooth_path,
    straight_baseline_dev,
    write_xodr,
)

ROAD_FILE = "road.xodr"
METHOD = "B"


def left_normal_shift(path: np.ndarray, dist: float) -> np.ndarray:
    d = np.gradient(path, axis=0)
    n = np.c_[-d[:, 1], d[:, 0]] / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
    return path + dist * n


def lane_of(t: float, width: float, n_right: int):
    """(lane id, offset so với tâm làn) của toạ độ ngang t; None nếu ngoài các làn phải."""
    j = int(math.floor(-t / width)) + 1
    if not 1 <= j <= n_right:
        return None
    return -j, t + (j - 0.5) * width


def lin(d):
    return xosc.TransitionDynamics(xosc.DynamicsShapes.linear, xosc.DynamicsDimension.time, max(d, 0.1))


STEP = xosc.TransitionDynamics(xosc.DynamicsShapes.step, xosc.DynamicsDimension.time, 0)


class Builder:
    def __init__(self):
        self.ents = xosc.Entities()
        self.init = xosc.Init()
        self.events = []        # (entity, Event)

    def speed_events(self, name, profile, scale=1.0, priority=xosc.Priority.override):
        for k, ((ta, _), (tb, vb)) in enumerate(zip(profile[:-1], profile[1:])):
            e = xosc.Event(f"{name}_v{k}", priority)
            e.add_trigger(sim_trigger(f"t_{name}_v{k}", ta + 0.01))
            e.add_action(f"{name}_v{k}", xosc.AbsoluteSpeedAction(max(vb, 0.0) * scale, lin(tb - ta)))
            self.events.append((name, e))

    def trajectory(self, name, pts: list[tuple[float, float, float]]):
        traj = xosc.Trajectory(f"{name}_path", False)
        traj.add_shape(xosc.Polyline([], [xosc.WorldPosition(x, y, 0, h) for x, y, h in pts]))
        e = xosc.Event(f"{name}_follow", xosc.Priority.override)
        e.add_trigger(sim_trigger(f"t_{name}_follow", 0.0))
        e.add_action(f"{name}_follow", xosc.FollowTrajectoryAction(traj, xosc.FollowingMode.position))
        self.events.append((name, e))

    def scenario(self, name, duration, road_file=ROAD_FILE):
        stop = xosc.ValueTrigger("stop", 0, xosc.ConditionEdge.none,
                                 xosc.SimulationTimeCondition(duration, xosc.Rule.greaterThan), "stop")
        sb = xosc.StoryBoard(self.init, stop)
        for i, (who, e) in enumerate(self.events):
            m = xosc.Maneuver(f"m{i}")
            m.add_event(e)
            sb.add_maneuver(m, who)
        return xosc.Scenario(name, "ScenarioMiner road-geometry", xosc.ParameterDeclarations(), self.ents, sb,
                             xosc.RoadNetwork(roadfile=road_file), xosc.Catalog())


def path_points(track: dict, every: float = 0.5, min_gap: float = 1.0, tail: float = 15.0):
    """Điểm (x, y, h) của đường đi log: mỗi `every` s, bỏ điểm gần hơn `min_gap`, bo góc, kéo dài đoạn cuối."""
    t = np.asarray(track["t"])
    xy = np.c_[track["x"], track["y"]]
    idx = list(range(0, len(t), max(1, int(round(every / 0.1)))))
    if idx[-1] != len(t) - 1:
        idx.append(len(t) - 1)
    pts = [xy[idx[0]]]
    for i in idx[1:]:
        if np.hypot(*(xy[i] - pts[-1])) >= min_gap:
            pts.append(xy[i])
    if len(pts) < 2:
        return None
    pts = round_corners(pts)
    last = pts[-1] - pts[-2]
    pts.append(pts[-1] + last / np.hypot(*last) * tail)
    heads = [float(math.atan2(b[1] - a[1], b[0] - a[0])) for a, b in zip(pts[:-1], pts[1:])]
    heads.append(heads[-1])
    return [(float(p[0]), float(p[1]), h) for p, h in zip(pts, heads)]


def frenet_series(ref: RefLine, track: dict):
    return np.array([ref.project(x, y)[:2] for x, y in zip(track["x"], track["y"])])


def build_case(case: dict, out: Path):
    sid = case["scene_id"]
    trk, mp, raw_map, origin, events = load_scene(sid)
    ev = events[case["event_index"]]
    lg = logical_for(ev, trk, sid, case["event_index"])
    tracks = entity_tracks(lg, trk)
    ego = tracks["Ego"]
    kind = lg["event_type"]

    # ---- road
    e0x, e0y, e0h = ego["x"][0], ego["y"][0], ego["h"][0]
    _, width, n_left_same, n_right_same = lane_info(mp, e0x, e0y, e0h)
    k = n_left_same + 1                  # thứ tự làn của ego tính từ trái
    n_right = k + n_right_same
    base = ego_reference(trk, lg["ego_id"], mp)
    extra_smooth = 0

    def make_ref():
        """Đường tham chiếu; cua phải gắt hơn bề rộng các làn phía trong thì làm mượt thêm (đường thật không thể)."""
        nonlocal extra_smooth
        for passes in range(0, 60, 2):
            p = extend(smooth_path(base, passes) if passes else base, 150.0, 250.0)
            r = RefLine(left_normal_shift(p, (k - 0.5) * width))
            if min((g[5] for g in r.geoms), default=0.0) > -1.0 / (n_right * width + 0.5):
                extra_smooth = passes
                return r
        extra_smooth = passes
        return r

    for _ in range(4):                   # nới số làn để mọi xe cùng chiều lúc t = 0 nằm trên đường
        ref = make_ref()
        need_left = need_right = False
        for name, tr in tracks.items():
            if tr["kind"] != "car":
                continue
            s, t, h = ref.project(tr["x"][0], tr["y"][0])
            if abs(math.degrees(wrap(tr["h"][0] - h))) > SAME_DIR_DEG:
                continue
            if 0 < t < width * 1.5:
                need_left = True
            elif -(n_right + 1.5) * width < t < -n_right * width:
                need_right = True
        if need_left:
            k += 1
            n_right += 1
        elif need_right:
            n_right += 1
        else:
            break
    write_xodr(out / ROAD_FILE, ref, n_right, width)

    # ---- entities
    b = Builder()
    placement = {}

    def place_vehicle(name, tr, profile, v0):
        s, t, h = ref.project(tr["x"][0], tr["y"][0])
        on = lane_of(t, width, n_right)
        same = abs(math.degrees(wrap(tr["h"][0] - h))) <= SAME_DIR_DEG
        b.ents.add_scenario_object(name, _car(name.lower()))
        if on and same:
            lane, off = on
            b.init.add_init_action(name, xosc.TeleportAction(xosc.LanePosition(s, off, lane, 0)))
            placement[name] = dict(mode="lane", lane=lane, s=round(s, 2), offset=round(off, 2))
        else:
            pts = path_points(tr)
            x0, y0, h0 = (pts[0] if pts else (tr["x"][0], tr["y"][0], tr["h"][0]))
            b.init.add_init_action(name, xosc.TeleportAction(xosc.WorldPosition(x0, y0, 0, h0)))
            if pts:
                b.trajectory(name, pts)
            placement[name] = dict(mode="trajectory")
        b.init.add_init_action(name, xosc.AbsoluteSpeedAction(max(v0, 0.0), STEP))
        if profile:
            b.speed_events(name, profile)
        return placement[name]

    place_vehicle("Ego", ego, lg["ego_profile"], lg["ego_v0"])
    actor = tracks["Actor"]
    if kind == "pedestrian_crossing":
        b.ents.add_scenario_object("Actor", _ped())
        pts = path_points(actor, every=1.0, tail=25.0)
        x0, y0, h0 = pts[0]
        b.init.add_init_action("Actor", xosc.TeleportAction(xosc.WorldPosition(x0, y0, 0, h0)))
        b.init.add_init_action("Actor", xosc.AbsoluteSpeedAction(lg["actor_v0"], STEP))
        b.trajectory("Actor", pts)
        b.speed_events("Actor", lg["actor_profile"], priority=xosc.Priority.parallel)
        placement["Actor"] = dict(mode="trajectory")
    elif kind == "hard_braking":
        p = place_vehicle("Actor", actor, None, lg["actor_v0"])
        # 3 pha như xosc_gen: tới tốc độ đầu phanh, phanh với brake_decel, về tốc độ cuối cửa sổ
        e1 = xosc.Event("pre", xosc.Priority.override)
        e1.add_trigger(sim_trigger("t_pre", 0.05))
        e1.add_action("pre_v", xosc.AbsoluteSpeedAction(lg["brake_v_start"], lin(lg["t_event"])))
        v_after = max(lg["brake_v_start"] - lg["brake_decel"] * lg["event_dur"], 0.0)
        e2 = xosc.Event("brake", xosc.Priority.override)
        e2.add_trigger(sim_trigger("t_brake", lg["t_event"]))
        e2.add_action("brake", xosc.AbsoluteSpeedAction(v_after, xosc.TransitionDynamics(
            xosc.DynamicsShapes.linear, xosc.DynamicsDimension.rate, max(lg["brake_decel"], 0.5))))
        t3 = lg["t_event"] + lg["event_dur"]
        e3 = xosc.Event("post", xosc.Priority.override)
        e3.add_trigger(sim_trigger("t_post", t3))
        e3.add_action("post_v", xosc.AbsoluteSpeedAction(max(lg["actor_v1"], 0.0), lin(lg["duration"] - t3)))
        b.events += [("Actor", e1), ("Actor", e2), ("Actor", e3)]
        placement["Actor"]["brake"] = dict(t_event=lg["t_event"], decel=round(lg["brake_decel"], 2))
        del p
    else:   # cut_in
        p = place_vehicle("Actor", actor, None, lg["actor_v0"])
        b.speed_events("Actor", lg["actor_profile"], priority=xosc.Priority.parallel)
        if p["mode"] == "lane":
            st = frenet_series(ref, actor)
            lat = st[:, 1]
            d = lat[-1] - lat[0]
            if abs(d) > 0.5:
                frac = (lat - lat[0]) / d
                i10, i90 = int(np.argmax(frac >= 0.1)), int(np.argmax(frac >= 0.9))
                lc_start, lc_dur = i10 / 10, max((i90 - i10) / 10, 1.0)
                end = lane_of(lat[-1], width, n_right) or (p["lane"], 0.0)
                e = xosc.Event("cut_in", xosc.Priority.override)
                e.add_trigger(sim_trigger("t_lc", lc_start))
                e.add_action("lane_change", xosc.AbsoluteLaneChangeAction(end[0], xosc.TransitionDynamics(
                    xosc.DynamicsShapes.sinusoidal, xosc.DynamicsDimension.time, lc_dur), target_lane_offset=end[1]))
                b.events.append(("Actor", e))
                p.update(lc_start=lc_start, lc_duration=lc_dur, target_lane=end[0], target_offset=round(end[1], 2))

    for name, tr in tracks.items():
        if name.startswith("Bg"):
            d = series(trk, tr["track_id"], lg["f0"], lg["f1"])
            place_vehicle(name, tr, _speed_profile(d, lg["f0"], lg["f1"]), tr["v"][0])

    sc = b.scenario(f"{kind}_{sid[:8]}", lg["duration"])
    sc.write_xml(str(out / "scenario.xosc"))

    # ---- simulate + compare
    sim = simulate(out / "scenario.xosc", lg["duration"])
    center = np.array([e0x, e0y])
    payload = dict(
        id=f"{sid[:8]}-{case['event_index']}", scene_id=sid, event_type=kind, tags=case["tags"],
        duration=lg["duration"], t_event=lg["t_event"], ego_track=lg["ego_id"], actor_track=lg["actor_id"],
        map=map_payload(raw_map, origin, center),
        road=dict(width=round(width, 2), n_right=n_right, extra_smooth=extra_smooth,
                  lines=[ref.offset_line(-j * width) for j in range(n_right + 1)]),
        placement=placement, log=tracks, sim=None, metrics=None, sim_ok=False, errors="",
        baseline_max_rel_dev=straight_baseline_dev(lg),
    )
    if sim:
        payload.update(sim=sim["entities"], sim_ok=sim["sim_ok"], errors=sim["errors"],
                       metrics=metrics(tracks, sim["entities"]))
    return payload


def main(method_dir="b"):
    from viewer import write_html

    out_root = OUT_DIR / method_dir
    payloads = []
    for case in load_cases():
        d = out_root / f"{case['scene_id'][:8]}-{case['event_index']}"
        d.mkdir(parents=True, exist_ok=True)
        p = build_case(case, d)
        (d / "payload.json").write_text(json.dumps(p), encoding="utf-8")
        m = p["metrics"] or {}
        print(p["id"], p["event_type"], p["tags"], "sim_ok", p["sim_ok"],
              "max_rel_dev", (m.get("max_rel_dev") or {}).get("d"), "baseline", p["baseline_max_rel_dev"],
              {k: v["mode"] for k, v in p["placement"].items()})
        payloads.append(p)
    write_html(OUT_DIR / f"method_{method_dir}.html", payloads, METHOD_TITLE)


METHOD_TITLE = "Hướng B — một đường cong bám đường đi của ego"

if __name__ == "__main__":
    main(*sys.argv[1:])
