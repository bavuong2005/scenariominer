"""Thống kê kiểm tra vật lý (R14a) trên mọi scenario trong storage: số ca cảnh báo theo loại tình huống và mã.

usage (trong container api hoặc worker):
  python esmini_batch_check.py [--regenerate] [--out rows.jsonl]

Mặc định đọc `trajectory.json` đã lưu (quỹ đạo của generator lúc tạo Run) và chạy lại `check_trajectory`
với `physics_limits.json` hiện tại, nên dùng được để thử ngưỡng mới mà không chạy esmini.
`--regenerate` sinh lại `.xosc` từ `logical.json` bằng generator hiện tại và chạy esmini (chậm hơn, ~0,3 s/ca).
Lưu ý: bản ghi logic cũ không có `actor_path` (R42) nên người đi bộ đi vuông góc như R41.
"""
import argparse
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from scenariominer.pipeline_core.physics_check import check_trajectory

STORAGE = Path(os.getenv("SCENARIOMINER_STORAGE_ROOT", "/var/lib/scenariominer/artifacts")) / "scenarios"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--regenerate", action="store_true")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    if args.regenerate:
        from scenariominer.pipeline_core.generate import generate_and_simulate
        from scenariominer.pipeline_core.simulate import find_esmini
        esmini = find_esmini(os.environ.get("ESMINI_BIN"))
        if esmini is None:
            raise SystemExit("Không tìm thấy esmini (ESMINI_BIN).")

    rows = []
    for f in sorted(STORAGE.glob("*/logical.json")):
        p = json.loads(f.read_text(encoding="utf-8"))
        row = dict(id=f.parent.name, event_type=p.get("event_type"), ego_synthetic=p.get("ego_synthetic"))
        if args.regenerate:
            sim = generate_and_simulate(p, esmini).simulation
            result = sim.physics or {"status": "unknown", "violations": []}
        else:
            tj = f.parent / "trajectory.json"
            if not tj.exists():
                continue
            result = check_trajectory(json.loads(tj.read_text(encoding="utf-8")))
        row.update(status=result["status"], codes=sorted({f"{v['code']}:{v['actor']}" for v in result["violations"]}))
        rows.append(row)

    by_type = defaultdict(list)
    for r in rows:
        by_type[r["event_type"]].append(r)
    print(f"{len(rows)} scenario ({'sinh lại' if args.regenerate else 'trajectory.json đã lưu'})")
    for etype, rs in sorted(by_type.items()):
        status = Counter(r["status"] for r in rs)
        codes = Counter(c for r in rs for c in r["codes"])
        print(f"== {etype}: n={len(rs)} {dict(status)} | ego minh họa {sum(bool(r['ego_synthetic']) for r in rs)}")
        for code, n in codes.most_common():
            print(f"   {code:36s} {n}")
    if args.out:
        args.out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")


if __name__ == "__main__":
    main()
