"""Luật nới lỏng + ML (R1a, R25a): detector chạy với ngưỡng nới (`LOOSE_CFG`) để tìm ca nghi ngờ, model quyết định.

Model là một XGBoost 6 lớp (không có gì + 5 loại), lưu dạng JSON do `ml_labeling/train/train.ipynb` ghi ra
(`meta.json` + `model_<i>.json`), nạp từ `CANDIDATE_MODEL_PATH`. Đặc trưng lúc train
(`ml_labeling/scripts/build_cases.py`) và lúc chạy đều lấy từ `candidate_features`.
"""
import json
import math
from collections.abc import Mapping
from pathlib import Path

import numpy as np

from .ml_features import TYPES as MAP_TYPES
from .ml_features import Track, ml_features

ML_DETECTOR_NAME = "av2-rule-ml-detector"
META_FILE = "meta.json"

# Ngưỡng nới so với DETECTOR_CFG. Model được train trên ca tìm bằng đúng bộ ngưỡng này: đổi thì phải train lại.
# Lượt nới cũng không lọc theo làn bản đồ (`process_scenario(..., lane_filter=False)`).
LOOSE_CFG = dict(
    # cut-in
    CI_THW=3.0, CI_SUBJ_DEV=2.5, CI_ALIGN_DEG=35.0, CI_AFTER=5, CI_MOVE=0.5, CI_MOVE_FRAC=0.4, CI_IN_FRAC=0.1,
    CI_OUT_M=0.0, CI_TURN_MARGIN_DEG=30.0, CI_SUBJ_TOW=3.0,
    # phanh gấp
    BRAKE_THR=-2.5, BRAKE_MIN_FRAMES=4, BRAKE_MIN_V0=4.0, BRAKE_FOLLOW_TTC=4.0, BRAKE_FOLLOW_THW=4.0,
    BRAKE_FOLLOW_LAT=2.5, BRAKE_FOLLOW_ALIGN_DEG=45.0,
    # người đi bộ
    PED_TTC=4.0, PED_MAX_GAP=25.0, PED_CROSS_ANGLE=35.0, PED_ENTRY_MARGIN=1.8, PED_ROAD_MIN_FRAMES=1,
    PED_PASS_GAP_MIN=14.0, PED_PASS_GAP_MAX=30.0, PED_CONFLICT_MIN_FRAMES=4,
    # xe ngược chiều lấn làn
    OI_V_MIN=2.0, OI_DEPTH=0.3, OI_MIN_FRAMES=5, OI_MIN_DIST=4.0, OI_HEAD_ON_DEG=120.0, OI_CORR_MARGIN=2.0, OI_TTC=12.0,
    # cut-out
    CO_E_V_MIN=3.0, CO_IN_D=1.6, CO_IN_MIN=6, CO_OUT_MARGIN=0.0, CO_MOVE=0.8, CO_O_V_REL=0.85, CO_TTC=10.0,
    CO_O_HEAD_MARGIN=1.5, CO_EXIT_WITHIN=40,
)

_PREFIX = {"cut_in": "ci", "hard_braking": "hb", "pedestrian_crossing": "pc"}
# Trường của event không đưa vào đặc trưng: id, thông tin gán nhãn, hoặc chỉ lượt nới/lượt gốc mới có.
# `part` (phần log chia cho người gán nhãn) từng lọt vào model và làm điểm cao giả: model đoán theo người gán.
_SKIP_EVENT_FIELDS = {"event_type", "actor_id", "other_id", "obstacle_id", "t_start", "t_end", "nguon", "part",
                      "from_lane", "to_lane", "cutter_lane_change", "severity", "side"}


class CandidateModelError(Exception):
    """Lỗi model ML cho người dùng; thông điệp không chứa path (R27)."""


def loose_cfg(cfg: Mapping) -> dict:
    return {**cfg, **LOOSE_CFG}


def _stat(values, fn) -> float:
    return float(fn(values)) if np.isfinite(values).any() else math.nan


def candidate_features(ev: Mapping, trk, mp: Mapping) -> dict[str, float]:
    """Đặc trưng của một ứng viên. Giá trị không tính được thì không có khóa (model đọc là NaN)."""
    kind, actor, other = ev["event_type"], str(ev["actor_id"]), str(ev["other_id"])
    t0, t1 = int(ev["t_start"]), int(ev["t_end"])
    out = {f"ev_{k}": float(v) for k, v in ev.items()
           if k not in _SKIP_EVENT_FIELDS and isinstance(v, (bool, int, float, np.bool_, np.number))}
    if kind in MAP_TYPES:
        out.update({f"{_PREFIX[kind]}_{k}": v for k, v in ml_features(kind, trk, mp, actor, other, t0, t1).items()})
    tid = trk.track_id.astype(str)
    for role, name in (("actor", actor), ("other", other)):
        t = Track(trk[tid == name], mp, lanes=False)
        out[f"{role}_v"] = _stat(t.v[t0:t1 + 1], np.nanmean)
        out[f"{role}_acc_min"] = _stat(t.a[max(t0 - 10, 0):t1 + 11], np.nanmin)
        out[f"{role}_noise"] = _stat(np.abs(t.v - t.vp)[t0:t1 + 1], np.nanmean)
        out[f"{role}_len"], out[f"{role}_category"] = float(t.len), t.category
        out[f"{role}_is_av"] = float(name == "AV")
    return {k: round(v, 4) for k, v in out.items() if math.isfinite(v)}


class CandidateModel:
    """Model đã nạp. `score` trả xác suất ứng viên đúng là loại mà luật nới báo."""

    def __init__(self, meta: Mapping, boosters: list):
        try:
            self.types = list(meta["types"])
            self.features = list(meta["features"])
            self.thresholds = {t: float(meta["thresholds"][t]) for t in self.types}
            self.version = str(meta["version"])
        except (KeyError, TypeError, ValueError) as exc:
            raise CandidateModelError("File model ML sai định dạng.") from exc
        if not boosters or not all(0.0 <= v <= 1.0 for v in self.thresholds.values()):
            raise CandidateModelError("File model ML sai định dạng.")
        self._boosters = boosters

    @classmethod
    def load(cls, path: Path) -> "CandidateModel":
        path = Path(path)
        try:
            meta = json.loads((path / META_FILE).read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise CandidateModelError("Chưa có file model ML.") from exc
        except (OSError, ValueError) as exc:
            raise CandidateModelError("Không đọc được file model ML.") from exc
        try:
            import xgboost as xgb

            boosters = []
            for i in range(int(meta["n_models"])):
                b = xgb.Booster(model_file=str(path / f"model_{i}.json"))
                b.set_param({"nthread": 1})          # mỗi lần chấm vài dòng, nhiều luồng chỉ chậm thêm
                if b.num_features() != len(meta["features"]):
                    raise CandidateModelError("File model ML sai định dạng.")
                boosters.append(b)
        except CandidateModelError:
            raise
        except Exception as exc:      # thiếu xgboost, file model hỏng hoặc thiếu
            raise CandidateModelError(f"Không nạp được model ML ({type(exc).__name__}).") from exc
        return cls(meta, boosters)

    def require(self, event_types) -> None:
        missing = [t for t in event_types if t not in self.types]
        if missing:
            raise CandidateModelError("Model ML chưa có cho loại: " + ", ".join(missing) + ".")

    def score(self, event_type: str, features: Mapping[str, float]) -> float:
        """p(loại) / (p(loại) + p(không có gì)), trung bình trên các model: luật đã đoán loại, model xác nhận."""
        import xgboost as xgb

        x = {**features, **{f"is_{t}": float(t == event_type) for t in self.types}}
        row = np.array([[x.get(f, math.nan) for f in self.features]], dtype="float32")
        m = xgb.DMatrix(row, feature_names=self.features)
        k = self.types.index(event_type) + 1           # lớp 0 = không có gì
        ps = [b.predict(m)[0] for b in self._boosters]
        return float(np.mean([p[k] / max(p[k] + p[0], 1e-9) for p in ps]))

    def keep(self, event_type: str, probability: float) -> bool:
        return probability >= self.thresholds[event_type]

    def config(self, event_type: str) -> dict:
        return {"model_version": self.version, "estimator": "xgboost", "threshold": self.thresholds[event_type]}
