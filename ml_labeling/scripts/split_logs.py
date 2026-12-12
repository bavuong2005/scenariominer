"""Chia tập val AV2 Motion (24 988 log) theo thứ tự tên: part_1..part_4 mỗi phần 5 000 log để gán nhãn,
part_5_demo là phần còn lại (4 988 log, không gán nhãn, không train).

    python split_logs.py <thư mục val>
"""
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "splits"
PART_SIZE, N_PARTS = 5000, 4

if __name__ == "__main__":
    logs = sorted(p.name for p in Path(sys.argv[1]).iterdir() if p.is_dir())
    OUT.mkdir(exist_ok=True)
    names = [f"part_{k + 1}" for k in range(N_PARTS)] + ["part_5_demo"]
    for k, name in enumerate(names):
        part = logs[k * PART_SIZE:(k + 1) * PART_SIZE] if k < N_PARTS else logs[N_PARTS * PART_SIZE:]
        (OUT / f"{name}.txt").write_text("\n".join(part) + "\n", encoding="utf-8", newline="\n")
        print(name, len(part))
