"""Kiểm file nhãn trước khi push.

    python check_labels.py agent 1          # file agent của phần 1
    python check_labels.py human cut_in_1   # file người duyệt (cut_in_1, cut_in_2 hoặc tên loại)
    python check_labels.py summary          # tổng hợp nhãn của bốn agent theo loại
"""
import csv
import sys
from collections import Counter
from pathlib import Path

for _s in (sys.stdout, sys.stderr):       # terminal Windows mặc định không in được tiếng Việt
    _s.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parents[1]
VALUES = {"dung", "sai", "khong_ro"}


def read(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def summary():
    cases = read(HERE / "cases" / "cases.csv")
    labels = {r["case_id"]: r["label"] for p in (HERE / "labels" / "agent").glob("part_*.csv") for r in read(p)}
    print(f"{'loại':<22}{'phần':<9}{'ca':>6}{'đúng':>7}{'sai':>7}{'?':>6}{'thiếu':>7}{'% đúng':>9}")
    for t in dict.fromkeys(r["event_type"] for r in cases):
        for part in ("1", "2", "3", "4", "tất cả"):
            ids = [r["case_id"] for r in cases if r["event_type"] == t and part in (r["part"], "tất cả")]
            n = Counter(labels.get(i) for i in ids)
            judged = n["dung"] + n["sai"]
            rate = f"{100 * n['dung'] / judged:.0f}%" if judged else "-"
            print(f"{t:<22}{part:<9}{len(ids):>6}{n['dung']:>7}{n['sai']:>7}{n['khong_ro']:>6}{n[None]:>7}{rate:>9}")
        print()


def main():
    if sys.argv[1:] == ["summary"]:
        return summary()
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    mode, key = sys.argv[1], sys.argv[2]
    cases = read(HERE / "cases" / "cases.csv")
    if mode == "agent":
        want = {r["case_id"]: r["event_type"] for r in cases if r["part"] == key}
        path, cols = HERE / "labels" / "agent" / f"part_{key}.csv", ["case_id", "label", "reason"]
    else:
        # cut-in chia hai người: 1500 ca đầu là cut_in_1, còn lại là cut_in_2 (giống label.py)
        for i, r in enumerate([r for r in cases if r["event_type"] == "cut_in"]):
            r["event_type"] = "cut_in_1" if i < 1500 else "cut_in_2"
        want = {r["case_id"]: r["event_type"] for r in cases if r["event_type"] == key}
        path, cols = HERE / "labels" / "human" / f"{key}.csv", ["case_id", "label"]
    if not want:
        sys.exit(f"Không có ca nào cho '{key}'. Dùng: agent 1..4, hoặc human <loại>.")
    if not path.exists():
        sys.exit(f"Chưa có file {path}")
    rows, bad = read(path), []
    if not rows or list(rows[0]) != cols:
        bad.append(f"dòng đầu phải là: {','.join(cols)}")
    else:
        dup = [k for k, n in Counter(r["case_id"] for r in rows).items() if n > 1]
        bad += [f"trùng mã ca: {k}" for k in dup]
        for r in rows:
            if None in r:
                bad.append(f"{r['case_id']}: thừa cột (lý do có dấu phẩy thì đặt trong dấu ngoặc kép)")
            if r["case_id"] not in want:
                bad.append(f"mã ca lạ: {r['case_id']}")
            if r["label"] not in VALUES:
                bad.append(f"{r['case_id']}: nhãn '{r['label']}' phải là dung, sai hoặc khong_ro")
            if mode == "agent" and r["label"] in VALUES and not (r["reason"] or "").strip():
                bad.append(f"{r['case_id']}: thiếu lý do")
    for x in bad[:30]:
        print("LỖI", x)
    got = {r.get("case_id") for r in rows}
    miss = [k for k in want if k not in got]
    print(f"{len(want) - len(miss)}/{len(want)} ca đã có nhãn; còn thiếu {len(miss)}", miss[:10] if miss else "")
    count = Counter((want.get(r.get("case_id")), r.get("label")) for r in rows)
    for (k, v), n in sorted(count.items(), key=str):
        print(f"  {k}: {v} {n}")
    sys.exit(1 if bad or miss else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
