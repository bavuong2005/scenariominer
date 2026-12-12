"""Chạy gợi ý tham số độc lập, chưa qua API (R45–R47).

    python -m scenariominer.param_assist.cli check
    python -m scenariominer.param_assist.cli derived  <logical.json> [--value ego_speed=18 ...]
    python -m scenariominer.param_assist.cli preview  <logical.json> [--constraint min_ttc:1.5:3] [--range ego_speed:10:20]
    python -m scenariominer.param_assist.cli propose  <logical.json> "<mục tiêu>" [--parameters p.json] [--json]

`--parameters`: danh sách `Parameter` (key, range_min, range_max...) của Scenario; bỏ trống thì
lấy khoảng đề xuất 0,8/1,2 quanh giá trị đo. `check` và `propose` cần `ANTHROPIC_API_KEY`; model là
`PARAM_LLM_MODEL` (mặc định claude-opus-5-5). Đọc từ môi trường hoặc `.env` ở thư mục gốc repo (không ghi đè biến đã có).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .llm import check_connection, propose
from .tools import AssistSession


def load_dotenv_file() -> Path | None:
    """Nạp `.env` gần nhất (thư mục hiện tại rồi đi lên, sau đó theo vị trí package). Không ghi đè."""
    starts = [Path.cwd(), Path(__file__).resolve().parent]
    for start in starts:
        for folder in (start, *start.parents):
            path = folder / ".env"
            if path.is_file():
                for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, value = line.split("=", 1)
                    key, value = key.strip().removeprefix("export ").strip(), value.strip()
                    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                        value = value[1:-1]
                    os.environ.setdefault(key, value)
                return path
    return None


def _number(text: str) -> float | None:
    return None if text in ("", "-") else float(text)


def _pairs(items, sep="="):
    out = {}
    for item in items or []:
        key, value = item.split(sep, 1)
        out[key] = float(value)
    return out


def _constraints(items):
    out = []
    for item in items or []:
        quantity, lo, hi = (item.split(":") + ["", ""])[:3]
        out.append(dict(quantity=quantity, min=_number(lo), max=_number(hi)))
    return out


def _ranges(items):
    out = []
    for item in items or []:
        key, lo, hi = item.split(":")
        out.append(dict(key=key, min=float(lo), max=float(hi)))
    return out


def _bound(c) -> str:
    lo = "" if c.get("min") is None else f"{c['min']:g}"
    hi = "" if c.get("max") is None else f"{c['max']:g}"
    return f"[{lo or '−∞'}, {hi or '+∞'}]"


def print_preview(pv: dict) -> None:
    print(f"Xem trước lô: {pv['feasible_count']}/{pv['sampled']} ứng viên đạt ({pv['yield']:.1%}); "
          f"lô {pv['batch_size']} bộ: {'đủ' if pv['enough'] else 'KHÔNG đủ'}.")
    for key, (lo, hi) in pv["kept_ranges"].items():
        print(f"  bộ đạt có {key}: {lo:g} – {hi:g}")
    if pv["distribution"]:
        print(f"  phân bố {pv['target']}: " + ", ".join(
            f"{b['from']:g}–{b['to']:g}: {b['count']}" for b in pv["distribution"]))
    for ex in pv["examples"]:
        print("  ví dụ:", ex)


def print_brief(rec: dict) -> None:
    """Bản đọc nhanh của một lần `propose`."""
    print(f"Trạng thái: {rec['status']}" + (f" ({rec['error_code']})" if rec["error_code"] else ""))
    print(f"Model: {rec['model']} · {rec['latency_ms']} ms · token vào/ra {rec['input_tokens']}/{rec['output_tokens']}")
    for call in rec["tool_calls"]:
        result = call["result"]
        note = (f"đạt {result.get('feasible_count')}/{result.get('sampled')}" if "feasible_count" in result
                else result.get("error") or result.get("predicted_conflict") or "")
        print(f"  gọi {call['name']}({call['arguments']}) → {note}")
    proposal = rec.get("proposal")
    if proposal:
        print("Ràng buộc:")
        for c in proposal["constraints"]:
            print(f"  {c['quantity']} ∈ {_bound(c)}")
        if proposal.get("relax"):
            print("Bỏ điều kiện đúng chuẩn:", ", ".join(proposal["relax"]))
        if proposal["range_changes"]:
            print("Đề xuất nới Min/Max (engineer tự sửa nếu đồng ý):")
            for r in proposal["range_changes"]:
                print(f"  {r['key']}: {r['current_min']:g} – {r['current_max']:g}  →  {r['min']:g} – {r['max']:g}")
        print_preview(proposal["batch_preview"])
        print("Giải thích:", proposal["explanation"])
        if rec["validation"]["unverified_numbers"]:
            print("Cảnh báo: số không có nguồn:", ", ".join(rec["validation"]["unverified_numbers"]))
        for w in rec["validation"]["warnings"]:
            print("Cảnh báo:", w)
    elif rec.get("validation"):
        print("Kiểm tra:", json.dumps(rec["validation"], ensure_ascii=False, default=str)[:1500])
    elif rec.get("raw_output"):
        print("Chi tiết:", rec["raw_output"][:500])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="param_assist")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="kiểm ANTHROPIC_API_KEY và PARAM_LLM_MODEL")
    for name in ("derived", "preview", "propose"):
        p = sub.add_parser(name)
        p.add_argument("logical", type=Path)
        if name == "propose":
            p.add_argument("goal")
            p.add_argument("--json", action="store_true", help="in cả bản ghi ParameterAssist")
        p.add_argument("--parameters", type=Path)
        p.add_argument("--batch-size", type=int, default=None, help="số Concrete Scenario một lô (mặc định 10)")
        if name == "derived":
            p.add_argument("--value", action="append", help="khóa=giá trị")
        if name == "preview":
            p.add_argument("--constraint", action="append", help="đại lượng:min:max, bỏ trống một cận")
            p.add_argument("--range", action="append", help="khóa:min:max, miền tìm thay Min/Max")
            p.add_argument("--relax", action="append", help="mã điều kiện đúng chuẩn cần bỏ, ví dụ ACTOR_NOT_AHEAD")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # console Windows mặc định cp1252
    load_dotenv_file()

    if args.cmd == "check":
        out = check_connection()
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out["ok"] else 1
    logical = json.loads(args.logical.read_text(encoding="utf-8"))
    parameters = json.loads(args.parameters.read_text(encoding="utf-8")) if args.parameters else None
    if args.cmd == "propose":
        rec = propose(logical, parameters, args.goal, batch_size=args.batch_size)
        if args.json:
            json.dump(rec, sys.stdout, ensure_ascii=False, indent=2, default=str)
            sys.stdout.write("\n")
        else:
            print_brief(rec)
        return 0 if rec["status"] == "succeeded" else 1
    from .derived import BATCH_SIZE

    session = AssistSession(logical, parameters, args.batch_size or BATCH_SIZE)
    if args.cmd == "derived":
        out = session.compute_derived(_pairs(args.value))
    else:
        out = session.preview_batch(_constraints(args.constraint), _ranges(args.range), args.relax)
        if not out.get("error"):
            print_preview(out)
            return 0
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2, default=str)
    sys.stdout.write("\n")
    return 1 if out.get("error") else 0


if __name__ == "__main__":
    raise SystemExit(main())
