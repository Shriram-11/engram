import sqlite3
from contextlib import contextmanager
from pathlib import Path
from collections.abc import Iterator


@contextmanager
def connect(path: Path) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.create_collation(
        "CASEFOLD",
        lambda a, b: (a.casefold() > b.casefold()) - (a.casefold() < b.casefold()),
    )
    try:
        with db:
            yield db
    finally:
        db.close()


def migrate(path: Path) -> None:
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            db.execute(
                "CREATE TABLE expenses (id INTEGER PRIMARY KEY, amount_minor INTEGER NOT NULL CHECK(amount_minor > 0), currency TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL, expense_date TEXT NOT NULL)"
            )
            db.execute("PRAGMA user_version = 1")
        elif version != 1:
            raise RuntimeError(f"Unsupported database version: {version}")
