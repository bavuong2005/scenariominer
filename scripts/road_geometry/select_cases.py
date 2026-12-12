"""Chọn 10 event từ D:/Data cho thử nghiệm hình học đường.

Điều kiện: ego lấy từ log (không minh họa), qua `plausibility`, cut-in đo được thời gian đổi làn.
Ưu tiên ca không thẳng (cong / nút giao / cắt ngang); mỗi loại giữ 1 ca thẳng để đối chứng.
Quét scene theo thứ tự tên thư mục nên kết quả lặp lại được.
"""
import json
import sys

from common import CASES_FILE, DATA_DIR, OUT_DIR, geometry_tags, load_scene, logical_for, plausibility

QUOTA = {"cut_in": 4, "hard_braking": 3, "pedestrian_crossing": 3}
MAX_SCENES = int(sys.argv[1]) if len(sys.argv) > 1 else 1500


def main():
    pools = {k: {"curved": [], "straight": []} for k in QUOTA}
    scenes = sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir())[:MAX_SCENES]
    for n, sid in enumerate(scenes):
        try:
            trk, mp, _, _, events = load_scene(sid)
        except Exception as exc:          # scene hỏng: bỏ qua, thử nghiệm không cần đủ
            print("skip", sid, type(exc).__name__)
            continue
        for i, ev in enumerate(events):
            kind = ev["event_type"]
            if plausibility(ev):
                continue
            try:
                lg = logical_for(ev, trk, sid, i)
            except Exception:
                continue
            if lg["ego_synthetic"] or lg.get("lc_duration_defaulted") or lg["duration"] < 3:
                continue
            tags = geometry_tags(lg, trk, mp)
            bucket = "straight" if tags == ["thang"] else "curved"
            pools[kind][bucket].append(dict(scene_id=sid, event_index=i, event_type=kind, tags=tags,
                                            t_start=ev["t_start"], t_end=ev["t_end"], actor_id=ev["actor_id"]))
        done = all(len(p["curved"]) >= QUOTA[k] - 1 and len(p["straight"]) >= 1 for k, p in pools.items())
        if n % 100 == 0:
            print(n, {k: (len(p["curved"]), len(p["straight"])) for k, p in pools.items()})
        if done:
            break
    cases = []
    for kind, q in QUOTA.items():
        p = pools[kind]
        # đa dạng: ưu tiên ca có nhiều thẻ hình học, khác scene
        curved = sorted(p["curved"], key=lambda c: -len(c["tags"]))
        picked, seen = [], set()
        for c in curved:
            if c["scene_id"] not in seen and len(picked) < q - 1:
                picked.append(c)
                seen.add(c["scene_id"])
        picked += [c for c in p["straight"] if c["scene_id"] not in seen][: q - len(picked)]
        cases += picked
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CASES_FILE.write_text(json.dumps(cases, indent=1, ensure_ascii=False), encoding="utf-8")
    for c in cases:
        print(c["event_type"], c["scene_id"][:8], c["tags"])


if __name__ == "__main__":
    main()
