import os
from pathlib import Path

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://scenariominer:scenariominer@db:5432/scenariominer")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
STORAGE_ROOT = Path(os.getenv("SCENARIOMINER_STORAGE_ROOT", "/var/lib/scenariominer/artifacts"))
INTERNAL_DATA_ROOT = Path(os.getenv("INTERNAL_DATA_ROOT", "/var/lib/scenariominer/datasets/internal")).resolve()
AV2_DATA_ROOT = Path(os.getenv("AV2_DATA_ROOT", "/var/lib/scenariominer/datasets/av2")).resolve()
MOCK_PIPELINE = os.getenv("MOCK_PIPELINE", "true").lower() == "true"
# esmini cho RealPipeline; Dockerfile đặt sẵn /opt/esmini/bin/esmini. Trống => dò PATH.
ESMINI_BIN = os.getenv("ESMINI_BIN") or None
# Legacy static demo tokens are only for test/dev; Compose disables them by default.
DEMO_AUTH = os.getenv("DEMO_AUTH", "false").lower() == "true"
AUTH_COOKIE_SECURE = os.getenv("AUTH_COOKIE_SECURE", "true").lower() == "true"
AUTH_SESSION_HOURS = max(1, int(os.getenv("AUTH_SESSION_HOURS", "12")))
# Luật nới lỏng + ML (R1a): thư mục model (meta.json + model_*.json). Trống => chỉ chạy được detector luật.
CANDIDATE_MODEL_PATH = Path(os.environ["CANDIDATE_MODEL_PATH"]) if os.getenv("CANDIDATE_MODEL_PATH") else None
CARLA_REVIEW_ENABLED = os.getenv("CARLA_REVIEW_ENABLED", "false").lower() == "true"
