import os
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[3] / "data" / "engram.db"


def database_path() -> Path:
    return Path(os.environ.get("ENGRAM_DB_PATH", DEFAULT_DB))
