"""Chọn tập kiểm tra lớn, không trùng scene với 10 ca đã dùng để chỉnh `method_c.py`.

    python select_holdout.py [số ca mỗi loại = 20] [seed = 24]

Cùng điều kiện như `select_cases.py` (ego lấy từ log, qua `plausibility`, cut-in đo được thời gian đổi làn, cửa sổ
≥ 3 s) nhưng không ưu tiên hình học: duyệt scene theo thứ tự ngẫu nhiên (seed cố định), mỗi scene tối đa một ca,
nên tỉ lệ ca thẳng / cong / nút giao gần với dữ liệu. Ghi `report/road_geometry/cases_holdout.json`.
"""
import json
import random
import sys

from common import DATA_DIR, OUT_DIR, geometry_tags, load_cases, load_scene, logical_for
from scenariominer.pipeline_core.logical import GENERATOR_CFG, plausibility

PER_KIND = int(sys.argv[1]) if len(sys.argv) > 1 else 20
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 24
KINDS = ("cut_in", "hard_braking", "pedestrian_crossing")
HOLDOUT_FILE = OUT_DIR / "cases_holdout.json"


def main():
    used = {c["scene_id"] for c in load_cases()}
    scenes = sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir() and p.name not in used)
    random.Random(SEED).shuffle(scenes)
    picked = {k: [] for k in KINDS}
    for n, sid in enumerate(scenes):
        if all(len(v) >= PER_KIND for v in picked.values()):
            break
        try:
            trk, mp, _, _, events = load_scene(sid)
        except Exception as exc:          # scene hỏng: bỏ qua
            print("skip", sid, type(exc).__name__)
            continue
        order = list(range(len(events)))
        random.Random(f"{SEED}-{sid}").shuffle(order)
        for i in order:
            ev = events[i]
            kind = ev["event_type"]
            if kind not in picked or len(picked[kind]) >= PER_KIND or plausibility(ev, GENERATOR_CFG):
                continue
            try:
                lg = logical_for(ev, trk, sid, i)
            except Exception:
                continue
            if lg["ego_synthetic"] or lg.get("lc_duration_defaulted") or lg["duration"] < 3:
                continue
            picked[kind].append(dict(scene_id=sid, event_index=i, event_type=kind, tags=geometry_tags(lg, trk, mp),
                                     t_start=ev["t_start"], t_end=ev["t_end"], actor_id=ev["actor_id"]))
            break                         # một ca mỗi scene
        if n % 100 == 0:
            print(n, {k: len(v) for k, v in picked.items()})
    cases = [c for k in KINDS for c in picked[k]]
    HOLDOUT_FILE.write_text(json.dumps(cases, indent=1, ensure_ascii=False), encoding="utf-8")
    print(len(cases), "ca →", HOLDOUT_FILE)


if __name__ == "__main__":
    main()
