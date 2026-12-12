"""Unit tests for R43: up to 5 real background vehicles from log."""

import xml.etree.ElementTree as ET
from unittest.mock import Mock

import numpy as np
import pandas as pd
from scenariominer.pipeline_core.carla_review import BG_COLORS, compile_carla_xosc
from scenariominer.pipeline_core.logical import extract_background_actors
from scenariominer.pipeline_core.simulate import sim_to_trajectory
from scenariominer.pipeline_core.xosc_gen import build_xosc


def _make_tracks(specs):
    rows = []
    for tid, x0, y0, v, obj_type, heading in specs:
        for step in range(0, 21):
            rows.append({
                "track_id": tid, "timestep": step, "x": x0 + v * step * 0.1, "y": y0,
                "heading": heading, "speed_rep": v, "object_type": obj_type, "category": 2,
            })
    return pd.DataFrame(rows)


def test_extract_background_actors_caps_at_five_and_avoids_overlap():
    specs = [
        ("ego", 0.0, 0.0, 10.0, "vehicle", 0.0),
        ("act", 20.0, -3.5, 10.0, "vehicle", 0.0),
        ("too_close", 4.0, 0.0, 10.0, "vehicle", 0.0),       # < 8m from ego on lane -1 -> skipped
        ("opposite", 15.0, 3.5, 10.0, "vehicle", np.pi),     # opposite heading -> skipped
        ("ped", 12.0, -1.0, 1.2, "pedestrian", 0.0),         # not vehicle -> skipped
        ("bg1", 12.0, 0.0, 9.0, "vehicle", 0.0),
        ("bg2", -12.0, 0.0, 10.0, "vehicle", 0.0),
        ("bg3", -15.0, -3.5, 11.0, "bus", 0.0),
        ("bg4", 35.0, 0.0, 10.0, "vehicle", 0.0),
        ("bg5", 45.0, -3.5, 9.5, "vehicle", 0.0),
        ("bg6", 60.0, 0.0, 10.0, "vehicle", 0.0),            # 6th valid -> capped at 5
    ]
    trk = _make_tracks(specs)
    bgs = extract_background_actors(
        trk, 0, 20, np.array([0.0, 0.0]), 0.0, {"ego", "act"}, ego_lane=-1,
        occupied=[(-1, 0.0), (-2, 20.0)],
    )
    assert len(bgs) == 5
    assert [b["name"] for b in bgs] == ["Bg1", "Bg2", "Bg3", "Bg4", "Bg5"]
    assert all(b["track_id"] not in {"ego", "act", "too_close", "opposite", "ped"} for b in bgs)


def test_extract_background_actors_keeps_fewer_when_log_has_few():
    trk = _make_tracks([("ego", 0.0, 0.0, 10.0, "vehicle", 0.0), ("bg1", 15.0, -3.5, 8.0, "vehicle", 0.0)])
    bgs = extract_background_actors(
        trk, 0, 20, np.array([0.0, 0.0]), 0.0, {"ego"}, ego_lane=-1, occupied=[(-1, 0.0)],
    )
    assert len(bgs) == 1
    assert bgs[0]["name"] == "Bg1" and bgs[0]["lane"] == -2


def test_build_xosc_and_compile_carla_drops_out_of_bounds_bg(tmp_path):
    logical = {
        "event_id": "e1", "event_type": "hard_braking", "duration": 4.0,
        "gap0": 20.0, "lat0": 0.0, "ego_v0": 10.0, "actor_v0": 10.0, "actor_v1": 2.0,
        "t_event": 1.0, "event_dur": 2.0, "brake_v_start": 10.0, "brake_decel": 4.0,
        "ego_profile": [[0.0, 10.0], [4.0, 10.0]],
        "background_actors": [
            {"name": "Bg1", "track_id": "t1", "lane": -2, "s_offset": 15.0, "v0": 9.0, "speed_profile": [[0.0, 9.0], [4.0, 9.0]]},
            {"name": "Bg2", "track_id": "t2", "lane": -2, "s_offset": 500.0, "v0": 9.0, "speed_profile": [[0.0, 9.0], [4.0, 9.0]]},
        ],
    }
    xosc_path = tmp_path / "scenario.xosc"
    build_xosc(logical).write_xml(str(xosc_path))

    town_map = Mock()
    town_map.get_waypoint_xodr.side_effect = lambda road_id, lane, s: object() if 0 <= s <= 150 else None
    compiled = compile_carla_xosc(xosc_path.read_bytes(), town_map=town_map, road=tmp_path / "straight_road.xodr")
    root = ET.fromstring(compiled)

    names = [obj.get("name") for obj in root.findall("./Entities/ScenarioObject")]
    assert names == ["Ego", "Actor", "Bg1"]  # Bg2 at s_offset=500 was cleanly dropped
    bg_color = root.find("./Entities/ScenarioObject[@name='Bg1']/Vehicle/Properties/Property[@name='color']")
    assert bg_color is not None and bg_color.get("value") == BG_COLORS[0]


def test_sim_to_trajectory_includes_background_entities():
    sim = pd.DataFrame([
        {"name": "Ego", "time": 0.0, "x": 100.0, "y": -1.75, "h": 0.0, "speed": 10.0},
        {"name": "Ego", "time": 0.1, "x": 101.0, "y": -1.75, "h": 0.0, "speed": 10.0},
        {"name": "Actor", "time": 0.0, "x": 120.0, "y": -1.75, "h": 0.0, "speed": 10.0},
        {"name": "Actor", "time": 0.1, "x": 121.0, "y": -1.75, "h": 0.0, "speed": 10.0},
        {"name": "Bg1", "time": 0.0, "x": 115.0, "y": -5.25, "h": 0.0, "speed": 9.0},
        {"name": "Bg1", "time": 0.1, "x": 115.9, "y": -5.25, "h": 0.0, "speed": 9.0},
    ])
    traj = sim_to_trajectory(sim, "car")
    assert set(traj["entities"]) == {"Ego", "Actor", "Bg1"}
