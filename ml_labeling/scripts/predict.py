"""Chạy model đã train trên phần demo (hoặc phần bất kỳ). Model lấy ở ml_labeling/model/.

    python find_cases.py <val> <tạm> --parts 5 --name events_demo.jsonl
    python build_cases.py <val> <tạm>/events_demo.jsonl --out <tạm>/demo --features-only
    python predict.py <tạm>/demo            # ghi <tạm>/demo/predictions.csv

Cách 1 = luật 4.4.0, cách 3 = luật nới lỏng + ML.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

HERE = Path(__file__).resolve().parents[1]


def main():
    src, mdir = Path(sys.argv[1]), HERE / "model"
    meta = json.loads((mdir / "meta.json").read_text(encoding="utf-8"))
    df = pd.read_csv(src / "cases.csv").merge(pd.read_csv(src / "provenance.csv"), on="case_id")
    df = df.merge(pd.read_csv(src / "features.csv"), on="case_id").copy()
    for t in meta["types"]:
        df[f"is_{t}"] = (df.event_type == t).astype(int)
    x = df.reindex(columns=meta["features"]).to_numpy("float32")
    k = df.event_type.map({t: i + 1 for i, t in enumerate(meta["types"])}).to_numpy()
    p = np.zeros(len(df))
    for i in range(meta["n_models"]):
        m = xgb.Booster(model_file=mdir / f"model_{i}.json")
        q = m.predict(xgb.DMatrix(x, feature_names=meta["features"]))
        pk = q[np.arange(len(df)), k]
        p += pk / np.maximum(pk + q[:, 0], 1e-9) / meta["n_models"]
    df["probability"] = p.round(4)
    df["cach_1"] = df.nguon == "goc"
    df["cach_3"] = p >= df.event_type.map(meta["thresholds"])
    cols = ["case_id", "event_type", "log", "t_start", "t_end", "probability", "cach_1", "cach_3"]
    df[cols].to_csv(src / "predictions.csv", index=False)
    print(df.groupby("event_type")[["cach_1", "cach_3"]].sum().assign(n_cases=df.event_type.value_counts()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
