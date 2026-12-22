import os
import sys
import tempfile
from pathlib import Path

import pytest

# lets tests import tests/helpers.py (pytest's importlib mode doesn't add this folder)
sys.path.insert(0, str(Path(__file__).parent))


def _gpu_available() -> bool:
    # biolaunch hands GPUs to containers but has no GPU code of its own.
    return False


def pytest_collection_modifyitems(config, items):
    """Skip GPU tests without a GPU, and real-engine tests unless asked for."""
    skip_gpu = pytest.mark.skip(reason="No GPU available")
    skip_engine = pytest.mark.skip(reason="set BIOLAUNCH_TEST_ENGINE=docker|podman to run")
    for item in items:
        if "gpu" in item.keywords and not _gpu_available():
            item.add_marker(skip_gpu)
        if "engine" in item.keywords and not os.environ.get("BIOLAUNCH_TEST_ENGINE"):
            item.add_marker(skip_engine)


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path, monkeypatch):
    """Every test gets its own settings, history, sessions and runtime folders."""
    for var, sub in (
        ("BIOLAUNCH_CONFIG_DIR", "config"),
        ("BIOLAUNCH_STATE_DIR", "state"),
        ("BIOLAUNCH_DATA_DIR", "data"),
        ("BIOLAUNCH_RUNTIME_DIR", "run"),
    ):
        monkeypatch.setenv(var, str(tmp_path / sub))
    monkeypatch.setenv("BIOLAUNCH_SITE_DIR", str(tmp_path / "site"))
    monkeypatch.setenv("BIOLAUNCH_REGISTRY", str(tmp_path / "no-registry"))
    # Tools' temporary folders go here, not in this computer's own /tmp.
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    return tmp_path
