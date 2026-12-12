"""Cấu hình test `apps/api`: đặt env trước khi import `scenariominer` (config đọc env lúc import)."""
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"
AV2_ROOT = FIXTURES / "av2"
SCENE_ID = "3840ea5e-d050-4f75-ad39-bd328a9026f4"

_TMP = Path(tempfile.mkdtemp(prefix="scenariominer-test-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["SCENARIOMINER_STORAGE_ROOT"] = str(_TMP / "artifacts")
os.environ["AV2_DATA_ROOT"] = str(AV2_ROOT)
os.environ["INTERNAL_DATA_ROOT"] = str(_TMP / "internal")
# Legacy API tests use demo tokens; real authentication tests explicitly disable this flag.
os.environ["DEMO_AUTH"] = "true"
os.environ.setdefault("MPLBACKEND", "Agg")
sys.path.insert(0, str(HERE.parent))


@pytest.fixture(scope="session")
def golden():
    return json.loads((FIXTURES / "golden_3840ea5e.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def scene_dir():
    return AV2_ROOT / "val" / SCENE_ID


CONFLICT_SCENE_ID = "0a85bcf8-47a8-4e02-9c16-205bd1454b8c"


@pytest.fixture(scope="session")
def conflict_scene_dir():
    """Scene có phanh gấp và người đi bộ theo detector 4.0.0 (R54)."""
    return AV2_ROOT / "val" / CONFLICT_SCENE_ID


@pytest.fixture(scope="session")
def esmini_path():
    from scenariominer.pipeline_core.simulate import find_esmini
    return find_esmini(os.environ.get("ESMINI_BIN"))


@pytest.fixture
def bypass_town05_for_storage_tests(monkeypatch):
    """Older esmini/API storage tests isolate admission at its worker seam.

    The real gate is exercised in test_town05_admission.
    This is explicit, never an autouse fixture or a production bypass flag.
    """
    from scenariominer import worker

    monkeypatch.setattr(worker, "admit_town05", lambda *_: None)
