"""Tổng hợp lệch dọc/ngang lớn nhất của Ego và Actor (esmini so với log) trên một thư mục kết quả.

    python summarize.py <method_dir> [cases.json] [ngưỡng m = 1.0]

Đọc `report/road_geometry/<method_dir>/<ca>/payload.json`. In tỉ lệ ca đạt (cả bốn đại lượng < ngưỡng; dòng [error]
trong log esmini không tính là trượt, chỉ đếm riêng), trung vị và p90 từng đại lượng theo loại tình huống, rồi danh sách
ca không đạt kèm thẻ hình học và lỗi esmini.
"""
import json
import sys
from pathlib import Path

import numpy as np
from common import OUT_DIR, load_cases

QTY = (("ego", "lon"), ("ego", "lat"), ("actor", "lon"), ("actor", "lat"))


def main():
    mdir = sys.argv[1]
    cases = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")) if len(sys.argv) > 2 else load_cases()
    limit = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    rows, missing = [], []
    for c in cases:
        cid = f"{c['scene_id'][:8]}-{c['event_index']}"
        f = OUT_DIR / mdir / cid / "payload.json"
        if not f.exists():
            missing.append(cid)
            continue
        p = json.loads(f.read_text(encoding="utf-8"))
        m = p.get("metrics") or {}
        vals = [abs(m[e][k]["d"]) if m.get(e) and m[e].get(k) else np.nan for e, k in QTY]
        worst = max(QTY, key=lambda q: -1 if np.isnan(vals[QTY.index(q)]) else vals[QTY.index(q)])
        rows.append(dict(id=cid, kind=c["event_type"], tags=c.get("tags", []), v=vals, ok=bool(p.get("sim_ok")),
                         worst=worst, t=(m.get(worst[0]) or {}).get(worst[1], {}).get("t"),
                         errors=p.get("errors") or "", placement={k: p["placement"].get(k, {}).get("mode")
                                                                   for k in ("Ego", "Actor")}))
    print(f"{mdir}: {len(rows)} ca" + (f", thiếu {len(missing)}" if missing else ""))
    for kind in sorted({r["kind"] for r in rows}) + ["(tất cả)"]:
        rs = [r for r in rows if kind == "(tất cả)" or r["kind"] == kind]
        v = np.array([r["v"] for r in rs], float)
        good = [r for r in rs if not np.isnan(r["v"]).any() and max(r["v"]) < limit]
        nerr = sum(1 for r in rs if r["errors"])
        cells = "  ".join(f"{e}.{k} {np.nanmedian(v[:, i]):.2f}/{np.nanpercentile(v[:, i], 90):.2f}"
                          for i, (e, k) in enumerate(QTY))
        print(f"  {kind:20s} đạt {len(good)}/{len(rs)}  esmini báo lỗi {nerr}  (trung vị/p90 m) {cells}")
    bad = [r for r in rows if np.isnan(r["v"]).any() or max(r["v"]) >= limit]
    if bad:
        print(f"Không đạt (≥ {limit} m), cột: Ego dọc, Ego ngang, Actor dọc, Actor ngang:")
    for r in sorted(bad, key=lambda r: -np.nan_to_num(max(r["v"]), nan=99)):
        print(f"  {r['id']} {r['kind']:19s} " + " ".join(f"{x:5.2f}" for x in r["v"])
              + f"  max {r['worst'][0]}.{r['worst'][1]}@{r['t']}  {r['placement']}  {','.join(r['tags'])}"
              + (f"  ! {str(r['errors'])[:110]}" if r["errors"] else ""))


if __name__ == "__main__":
    main()
