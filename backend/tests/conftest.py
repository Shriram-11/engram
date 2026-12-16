"""Keep both import-time and per-test default app databases disposable."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest


# main.app is created during test collection, before fixtures are active.
_original_path = os.environ.get("ENGRAM_DB_PATH")
_collection_directory = TemporaryDirectory(prefix="engram-pytest-")
os.environ["ENGRAM_DB_PATH"] = str(Path(_collection_directory.name) / "collection.db")


@pytest.fixture(autouse=True)
def isolate_default_database(monkeypatch, tmp_path):
    monkeypatch.setenv("ENGRAM_DB_PATH", str(tmp_path / "default.db"))


def pytest_unconfigure():
    if _original_path is None:
        os.environ.pop("ENGRAM_DB_PATH", None)
    else:
        os.environ["ENGRAM_DB_PATH"] = _original_path
    _collection_directory.cleanup()
