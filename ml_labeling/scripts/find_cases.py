"""Bước 1: tìm các ca cần gán nhãn trong 20 000 log (part_1..part_4).

    python find_cases.py <thư mục val> <thư mục tạm> [số log để thử] [--parts 1,2,3,4] [--workers 6]

Với mỗi log chạy hai lượt: detector 4.4.0 đúng cấu hình ("goc") và cùng detector với ngưỡng nới lỏng ("noi"). Lượt nới
cho ca gần đúng và ca detector 4.4.0 bỏ sót; thiếu nó thì model chỉ học lại những gì luật đã báo.
Ra: <thư mục tạm>/events.jsonl (mỗi dòng một ca). Chạy lại thì bỏ qua log đã xong.
"""
import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parent / "apps" / "api"))

from scenariominer.pipeline_core.candidate_filter import LOOSE_CFG as LOOSE  # noqa: E402


def clean(v):
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return v
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float):
        return round(v, 4) if math.isfinite(v) else None
    return v


def detect_all(trk, mp, cfg, strict):
    from scenariominer.pipeline_core import detect as d
    graph = {k: v["succ"] for k, v in mp["lanes"].items()}

    def lane_fn(xy, hd):
        return d.assign_lanes(xy, hd, mp)[0]

    use = (lane_fn, graph) if strict else (None, None)
    return (d.detect_cut_ins_path(trk, cfg, *use) + d.detect_hard_braking(trk, cfg) + d.detect_ped_crossing(trk, mp, cfg)
            + d.detect_oncoming_intrusion(trk, mp, cfg) + d.detect_cut_out(trk, mp, cfg, *use))


def same_case(a, b):
    pair = a["event_type"] in ("cut_in", "cut_out")
    return (a["event_type"] == b["event_type"] and str(a["actor_id"]) == str(b["actor_id"])
            and (not pair or str(a.get("other_id")) == str(b.get("other_id")))
            and a["t_start"] <= b["t_end"] and b["t_start"] <= a["t_end"])


def scan(job):
    sdir, part = job
    try:
        from scenariominer.pipeline_core import detect as d
        from scenariominer.pipeline_core.logical import plausibility
        df, m = d.load_scenario(sdir)
        origin = d.get_origin(df)
        trk = d.preprocess_tracks(df, origin)
        trk["track_id"] = trk.track_id.astype(str)
        mp = d.build_map(m, origin)
        kept = []
        for src, cfg in (("goc", dict(d.DETECTOR_CFG)), ("noi", {**d.DETECTOR_CFG, **LOOSE})):
            for ev in detect_all(trk, mp, cfg, src == "goc"):
                if any(same_case(ev, k) for k in kept):
                    continue
                if src == "goc" and plausibility(ev):
                    src_ev = "noi"          # pipeline loại ca này vì gia tốc vô lý, không tính là 4.4.0 báo
                else:
                    src_ev = src
                kept.append({**{k: clean(v) for k, v in ev.items()}, "nguon": src_ev})
        return dict(scene=sdir.name, part=part, events=kept)
    except Exception as exc:  # noqa: BLE001
        return dict(scene=sdir.name, part=part, events=[], error=f"{type(exc).__name__}: {exc}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("val", type=Path)
    ap.add_argument("tmp", type=Path)
    ap.add_argument("limit", type=int, nargs="?")
    ap.add_argument("--parts", default="1,2,3,4")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--name", default="events.jsonl")
    a = ap.parse_args()
    a.tmp.mkdir(parents=True, exist_ok=True)
    dst = a.tmp / a.name
    done = {json.loads(x)["scene"] for x in open(dst, encoding="utf-8")} if dst.exists() else set()
    jobs = []
    for k in a.parts.split(","):
        f = next((HERE / "splits").glob(f"part_{k}*.txt"))
        jobs += [(a.val / s, int(k)) for s in f.read_text(encoding="utf-8").split() if s not in done]
    jobs = jobs[:a.limit] if a.limit else jobs
    n = err = 0
    with open(dst, "a", encoding="utf-8") as f, ProcessPoolExecutor(a.workers) as ex:
        for i, r in enumerate(ex.map(scan, jobs, chunksize=8), 1):
            f.write(json.dumps(r) + "\n")
            n += len(r["events"])
            err += "error" in r
            if i % 250 == 0:
                f.flush()
                print(f"{i}/{len(jobs)} log, {n} ca, {err} lỗi", flush=True)
    print(f"xong {len(jobs)} log, {n} ca, {err} lỗi")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
