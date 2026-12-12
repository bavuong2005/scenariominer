"""Chạy kịch bản hướng C (bản đồ AV2 → OpenDRIVE) trên CARLA/ScenarioRunner, không đổi sang Town05.

Chạy trong container carla-worker, CARLA -nullrhi trên host:

    python carla_run.py <method_dir> [case-prefix ...]

Mỗi ca, thư mục `report/road_geometry/carla_<method_dir>/<ca>/`:
- `carla.xosc`: `scenario.xosc` (OpenSCENARIO 1.3 cho esmini) dịch sang 1.0 bằng `compile_carla_xosc` của sản phẩm
  (controller R40, Audi A2), `LogicFile` trỏ vào `road.xodr` cạnh nó: ScenarioRunner tự gọi
  `generate_opendrive_world`. `LaneChangeAction` của c2 (chỉ đổi số làn trong 0,1 s) đổi sang dạng ScenarioRunner nhận
  (`RelativeTargetLane`, theo quãng đường `LC_DISTANCE_M`) vì hàm của sản phẩm chỉ biết đổi làn của Actor cut-in.
- `sr.out`, `control_log.csv` (control_logger.py mỗi tick), `result.json`: lệch dọc/ngang lớn nhất của Ego/Actor
  so với log (cùng `common.along_across` như esmini; trục y CARLA ngược OpenDRIVE).
"""
import json
import os
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import xmlschema
from common import OUT_DIR, along_across
from scenariominer.pipeline_core.carla_review import compile_carla_xosc, write_controller

SR = Path(os.getenv("SCENARIO_RUNNER_ROOT", "/opt/scenario_runner-0.9.16"))
LOGGER = Path(__file__).resolve().parents[1] / "carla_physics" / "control_logger.py"
HOST, PORT = os.getenv("CARLA_HOST", "host.docker.internal"), os.getenv("CARLA_PORT", "2000")
LC_DISTANCE_M = 2.0
# ScenarioRunner 0.9.16: AssignRouteAction trong Storyboard tạo ChangeActorWaypoints(times=None) rồi gọi len(None).
# Vá lúc chạy (không sửa file của ScenarioRunner): times mặc định là danh sách rỗng.
SR_WRAPPER = """
import runpy, sys
from srunner.scenariomanager.scenarioatomics import atomic_behaviors as ab
_init = ab.ChangeActorWaypoints.__init__
def _patched(self, actor, waypoints, times=None, *a, **k):
    _init(self, actor, waypoints, list(times) if times else [None] * len(waypoints), *a, **k)
    if not times:
        self._times = []
ab.ChangeActorWaypoints.__init__ = _patched
# Gán lại đúng controller đang dùng: SR gọi reset() lên chính nó (local_planner = None) rồi gán lại -> crash.
_upd = ab.ChangeActorControl.update
def _upd_patched(self):
    d = getattr(ab.py_trees.blackboard.Blackboard(), "ActorsWithController", None) or {}
    if d.get(self._actor.id) is self._actor_control:
        return ab.py_trees.common.Status.SUCCESS
    return _upd(self)
ab.ChangeActorControl.update = _upd_patched
# GlobalRoutePlanner: đoạn topology có next() rỗng (làn cụt ngắn của bản đồ AV2) làm _build_topology IndexError.
from agents.navigation import global_route_planner as grp
_bt = grp.GlobalRoutePlanner._build_topology
def _bt_patched(self):
    real, res = self._wmap, self._sampling_resolution
    def ok(a, b):
        end, w = b.transform.location, a
        if a.transform.location.distance(end) <= res:
            return True
        for _ in range(5000):
            nxt = w.next(res)
            if not nxt:
                return False
            w = nxt[0]
            if w.transform.location.distance(end) <= res:
                return True
        return False
    class _Map:
        def __getattr__(self, n):
            return getattr(real, n)
        def get_topology(self):
            return [(a, b) for a, b in real.get_topology() if ok(a, b)]
    self._wmap = _Map()
    try:
        _bt(self)
    finally:
        self._wmap = real
grp.GlobalRoutePlanner._build_topology = _bt_patched
sys.argv = ["scenario_runner.py"] + sys.argv[1:]
runpy.run_path("scenario_runner.py", run_name="__main__")
"""


def _route_from_trajectory(follow) -> ET.Element:
    """Xe: FollowTrajectoryAction → AssignRouteAction qua cùng các điểm. ScenarioRunner đặt tốc độ theo mốc thời gian
    vertex (compile điền 0 → tốc độ vô hạn) và đánh chỉ số lệch khi route dày hơn; route giữ tốc độ theo
    `speed_profile` của controller R40. Đoạn có mốc thời gian (xe lùi) mất phần lùi: NpcVehicleControl không đi lùi."""
    assign = ET.Element("AssignRouteAction")
    route = ET.SubElement(assign, "Route", name="from_trajectory", closed="false")
    for pos in follow.iter("WorldPosition"):
        wp = ET.SubElement(route, "Waypoint", routeStrategy="shortest")
        ET.SubElement(wp, "Position").append(pos)
    return assign


def compile_case(src: Path, out: Path) -> dict:
    """carla.xosc + road.xodr + controller vào `out`; trả về số lệnh từng loại (để đọc kết quả)."""
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src / "road.xodr", out / "road.xodr")
    text = (src / "scenario.xosc").read_text(encoding="utf-8").replace("LaneChangeAction", "LaneChangeActionTMP")
    root = ET.fromstring(compile_carla_xosc(text.encode("utf-8")).decode("utf-8").replace("LaneChangeActionTMP",
                                                                                          "LaneChangeAction"))
    root.find("./RoadNetwork/LogicFile").set("filepath", "road.xodr")
    for lc in root.iter("LaneChangeAction"):
        lc.attrib.pop("targetLaneOffset", None)
        lc.find("LaneChangeActionDynamics").attrib.update(dynamicsShape="linear", dynamicsDimension="distance",
                                                          value=f"{LC_DISTANCE_M:.1f}")
    # ScenarioRunner/CARLA: độ lệch dương là sang PHẢI (get_offset_transform, PIDLateralController), ngược OpenSCENARIO
    for pos in root.iter("LanePosition"):
        if pos.get("offset") is not None:
            pos.set("offset", str(-float(pos.get("offset"))))
    for tgt in root.iter("AbsoluteTargetLaneOffset"):
        tgt.set("value", str(-float(tgt.get("value"))))
    vehicles = {o.get("name") for o in root.iter("ScenarioObject") if o.find("Vehicle") is not None}
    for group in root.iter("ManeuverGroup"):
        ref = group.find("./Actors/EntityRef")
        if ref is None or ref.get("entityRef") not in vehicles:
            continue
        for routing in group.iter("RoutingAction"):
            follow = routing.find("FollowTrajectoryAction")
            if follow is not None:
                routing.remove(follow)
                routing.append(_route_from_trajectory(follow))
    (out / "carla.xosc").write_bytes(ET.tostring(root, encoding="utf-8", xml_declaration=True))
    write_controller(out)
    xmlschema.XMLSchema(str(SR / "srunner/openscenario/OpenSCENARIO.xsd")).validate(str(out / "carla.xosc"))
    tags = {}
    for e in root.iter():
        if e.tag in ("LaneOffsetAction", "LaneChangeAction", "AssignRouteAction", "FollowTrajectoryAction",
                     "TraveledDistanceCondition"):
            tags[e.tag] = tags.get(e.tag, 0) + 1
    return tags


def run_case(out: Path, duration: float) -> str:
    # Dựng world trước (SR thấy bản đồ đang tải trùng file .xodr thì không reload), không tường: SR dựng tường 1 m ở
    # mép road, xe log sát mép làn ngoài không spawn được.
    # SR reload world khi logger đang gắn vào world cũ làm CARLA 0.9.16 dính assertion MultiStreamState.h:100.
    import carla
    client = carla.Client(HOST, int(PORT))
    client.set_timeout(120.0)
    data = (out / "road.xodr").read_text(encoding="utf-8")
    client.generate_opendrive_world(data[data.find("<OpenDRIVE"):], carla.OpendriveGenerationParameters(
        vertex_distance=2.0, wall_height=0.0, additional_width=0.6, smooth_junctions=True, enable_mesh_visibility=True))
    time.sleep(2)
    log = subprocess.Popen(["python", "-u", str(LOGGER), "--host", HOST, "--port", PORT, "--out",
                            str(out / "control_log.csv"), "--no-render", "--seconds", str(duration + 60)],
                           stdout=open(out / "logger.out", "w"), stderr=subprocess.STDOUT)
    time.sleep(3)
    with open(out / "sr.out", "w") as f:
        rc = subprocess.run(["timeout", "-s", "KILL", "150", "python", "-B", "-u", "-c", SR_WRAPPER, "--host", HOST, "--port",
                             PORT, "--trafficManagerPort", "8050", "--openscenario", str(out / "carla.xosc"),
                             "--sync", "--timeout", "60"], cwd=SR, stdout=f, stderr=subprocess.STDOUT).returncode
    try:
        log.wait(timeout=60)
    except subprocess.TimeoutExpired:
        log.kill()
    return f"SR exit {rc}"


def compare(p: dict, out: Path) -> dict:
    """Lệch dọc/ngang của Ego/Actor CARLA so với log, trên mốc thời gian của log (t = 0 ở tick đầu có xe)."""
    import csv
    rows = list(csv.DictReader(open(out / "control_log.csv", encoding="utf-8")))
    if not rows:
        return {}
    t0 = min(float(r["sim_time"]) for r in rows)
    res = {}
    for name in ("Ego", "Actor"):
        rs = [r for r in rows if r["role"] == name]
        lg = p["log"].get(name)
        if not rs or not lg:
            continue
        tl = np.asarray(lg["t"], float) - lg["t"][0]
        tc = np.array([float(r["sim_time"]) - t0 for r in rs])
        sim = dict(t=list(tc), x=[float(r["x"]) for r in rs], y=[-float(r["y"]) for r in rs])
        dev = along_across(dict(lg, t=list(tl)), sim, tl[tl <= tc[-1] + 1e-6])
        res[name.lower()] = {k: dict(d=round(float(v["d"]), 2), t=round(float(v["t"]), 1)) for k, v in dev.items()}
    return res


def main():
    mdir, prefs = sys.argv[1], sys.argv[2:]
    for src in sorted((OUT_DIR / mdir).iterdir()):
        if not (src / "scenario.xosc").exists() or (prefs and not any(src.name.startswith(x) for x in prefs)):
            continue
        out = OUT_DIR / f"carla_{mdir}" / src.name
        p = json.loads((src / "payload.json").read_text(encoding="utf-8"))
        try:
            tags = compile_case(src, out)
        except Exception as exc:
            print(src.name, "COMPILE FAILED", type(exc).__name__, str(exc)[:300], flush=True)
            continue
        try:
            status = run_case(out, float(p["duration"]))
            res = compare(p, out) if (out / "control_log.csv").exists() else {}
        except Exception as exc:
            print(src.name, "RUN FAILED", type(exc).__name__, str(exc)[:200], flush=True)
            continue
        (out / "result.json").write_text(json.dumps(dict(status=status, actions=tags, deviation=res), indent=1),
                                         encoding="utf-8")
        cells = " ".join(f"{e}.{k}={res[e][k]['d']:+.2f}@{res[e][k]['t']}" for e in ("ego", "actor") if e in res
                         for k in ("lon", "lat"))
        errs = [line.strip() for line in open(out / "sr.out", encoding="utf-8", errors="replace")
                if "rror" in line or "Unable" in line or "Exception" in line][:2]
        print(src.name, status, cells or "(không có dữ liệu)", tags, errs, flush=True)


if __name__ == "__main__":
    main()
