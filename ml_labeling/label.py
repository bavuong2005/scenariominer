"""Trang gán nhãn: chạy `python ml_labeling/label.py` rồi mở http://127.0.0.1:8700 (tự mở). Không cần cài thư viện.

Nhãn lưu ngay sau mỗi phím bấm vào ml_labeling/labels/human/<loại>.csv.
"""
import csv
import json
import os
import sys
import threading
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

for _s in (sys.stdout, sys.stderr):       # terminal Windows mặc định không in được tiếng Việt
    _s.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
CASES, LABELS = HERE / "cases", HERE / "labels"
TYPES = ("cut_in_1", "cut_in_2", "hard_braking", "pedestrian_crossing", "oncoming_intrusion", "cut_out")
VALUES = ("dung", "sai", "khong_ro")
LOCK = threading.Lock()


def read_csv(p):
    if not p.exists():
        return []
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


CASE_ROWS = read_csv(CASES / "cases.csv")
# Cut-in do hai người duyệt: 1500 ca đầu ghi cut_in_1.csv, phần còn lại ghi cut_in_2.csv, để không ai ghi chung file.
for _i, _r in enumerate([r for r in CASE_ROWS if r["event_type"] == "cut_in"]):
    _r["event_type"] = "cut_in_1" if _i < 1500 else "cut_in_2"
TYPE_OF = {r["case_id"]: r["event_type"] for r in CASE_ROWS}


def agent_labels():
    return {r["case_id"]: (r["label"], r.get("reason", "")) for p in sorted((LABELS / "agent").glob("part_*.csv"))
            for r in read_csv(p)}


def human_labels(kind):
    return {r["case_id"]: r["label"] for r in read_csv(LABELS / "human" / f"{kind}.csv")}


def save(case_id, label):
    kind = TYPE_OF[case_id]
    with LOCK:
        rows = human_labels(kind)
        if label:
            rows[case_id] = label
        else:
            rows.pop(case_id, None)
        p = LABELS / "human" / f"{kind}.csv"
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write("case_id,label\n" + "".join(f"{k},{rows[k]}\n" for k in sorted(rows)))
        os.replace(tmp, p)


class Handler(BaseHTTPRequestHandler):
    def send(self, body, ctype="application/json", code=200):
        body = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path == "/":
            return self.send((HERE / "label.html").read_bytes(), "text/html")
        if self.path.startswith("/api/cases/"):
            kind = self.path.rsplit("/", 1)[1]
            if kind not in TYPES:
                return self.send("{}", code=404)
            ag, hu = agent_labels(), human_labels(kind)
            return self.send(json.dumps([dict(id=r["case_id"], agent=ag.get(r["case_id"], (None, ""))[0],
                                              reason=ag.get(r["case_id"], (None, ""))[1], label=hu.get(r["case_id"]))
                                         for r in CASE_ROWS if r["event_type"] == kind]))
        if self.path.startswith("/api/viz/"):
            cid = self.path.rsplit("/", 1)[1]
            try:
                with zipfile.ZipFile(CASES / "viz" / f"{TYPE_OF[cid].removesuffix('_1').removesuffix('_2')}.zip") as z:
                    return self.send(z.read(cid + ".json"))
            except KeyError:
                return self.send("{}", code=404)
        return self.send("{}", code=404)

    def do_POST(self):  # noqa: N802
        # chỉ nhận JSON từ chính trang này: trang web khác không gửi được kiểu nội dung này nếu không xin phép
        if self.path != "/api/label" or self.headers.get("Content-Type") != "application/json":
            return self.send("{}", code=404)
        r = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if r.get("id") not in TYPE_OF or r.get("label") not in (*VALUES, None):
            return self.send("{}", code=400)
        save(r["id"], r["label"])
        return self.send("{}")

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8700
    url = f"http://127.0.0.1:{port}"
    print(f"{len(CASE_ROWS)} ca. Mở {url} (Ctrl+C để dừng)")
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    if "--no-open" not in sys.argv:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
