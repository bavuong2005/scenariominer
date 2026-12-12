"""Gom dữ liệu train thành ml_labeling/train/train_data.zip để tải lên Colab.   python pack_for_colab.py"""
import sys
import zipfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):       # terminal Windows mặc định không in được tiếng Việt
    _s.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parents[1]
files = [HERE / "cases" / n for n in ("cases.csv", "features.csv", "provenance.csv")]
files += sorted((HERE / "labels" / "human").glob("*.csv"))
out = HERE / "train" / "train_data.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for f in files:
        z.write(f, f.relative_to(HERE).as_posix())
print(out, "gồm", len(files), "file")
