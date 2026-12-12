"""Chuẩn bị một ca kiểm tra vật lý CARLA từ bản esmini của scenario.

usage (trong carla-worker): python prepare_case.py <esmini.xosc> <case_dir> [--town05]

Đầu vào là `esmini/{code}.xosc` trong ZIP tải từ web, `straight_road.xodr` nằm cạnh nó.
Ghi vào <case_dir>:
- `reference.json`: quỹ đạo esmini của chính file đó (mốc so sánh, cùng dạng trajectory.json);
- `carla.xosc`: bản OpenSCENARIO 1.0 do `compile_carla_xosc` tạo (như job hàng duyệt), đường thẳng hoặc Town05;
- `straight_road.xodr`, `scenariominer_vehicle_control.py` (controller R40, ScenarioRunner tìm cạnh `.xosc`);
- `case.json`: bản đồ, loại actor, thời lượng.
XML được kiểm theo XSD OpenSCENARIO của ScenarioRunner. `--town05` cần server CARLA đang chạy.
"""
import argparse
import json
import os
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import xmlschema
from scenariominer.pipeline_core.carla_review import compile_carla_xosc, write_controller
from scenariominer.pipeline_core.simulate import run_esmini, sim_to_trajectory


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path, help="bản esmini của scenario (.xosc)")
    ap.add_argument("case_dir", type=Path)
    ap.add_argument("--town05", action="store_true", help="đặt lên Town05 như video hàng duyệt")
    args = ap.parse_args()

    d = args.case_dir
    d.mkdir(parents=True, exist_ok=True)
    road = args.source.parent / "straight_road.xodr"
    if road.resolve() != (d / road.name).resolve():
        shutil.copyfile(road, d / road.name)
    source = args.source.read_bytes()
    root = ET.fromstring(source)
    duration = float(root.find("./Storyboard/StopTrigger//SimulationTimeCondition").get("value"))
    kind = "pedestrian" if root.find(".//Entities//Pedestrian") is not None else "car"

    out = run_esmini(args.source, duration, Path(os.environ["ESMINI_BIN"]))
    if not out["sim_ok"]:
        raise SystemExit(f"esmini không chạy được bản nguồn: {out.get('errors')}")
    (d / "reference.json").write_text(json.dumps(sim_to_trajectory(out["sim"], kind)), encoding="utf-8")

    if args.town05:
        import carla
        from scenariominer.pipeline_core.carla_review import _load_review_world
        client = carla.Client(os.getenv("CARLA_HOST", "host.docker.internal"), int(os.getenv("CARLA_PORT", "2000")))
        world = _load_review_world(client)
        carla_xosc = compile_carla_xosc(source, town_map=world.get_map(), road=d / road.name)
    else:
        carla_xosc = compile_carla_xosc(source)
    (d / "carla.xosc").write_bytes(carla_xosc)
    write_controller(d)
    xsd = Path(os.environ["SCENARIO_RUNNER_ROOT"]) / "srunner/openscenario/OpenSCENARIO.xsd"
    xmlschema.XMLSchema(str(xsd)).validate(str(d / "carla.xosc"))
    case = dict(map="town05" if args.town05 else "straight", kind=kind, duration=duration, source=args.source.name)
    (d / "case.json").write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
    print(f"{d}: {case} | esmini ok | XSD ok")


if __name__ == "__main__":
    main()
