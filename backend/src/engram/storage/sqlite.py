import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from engram.domain_model.expense_values import Category, Currency, utc_text


@contextmanager
def connect(path: Path) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.create_function(
        "casefold",
        1,
        lambda value: value.casefold() if value is not None else None,
        deterministic=True,
    )
    try:
        with db:
            yield db
    finally:
        db.close()


def create_schema(db):
    categories = ",".join("'" + c.value + "'" for c in Category)
    currencies = ",".join("'" + c.value + "'" for c in Currency)
    db.execute(
        f"""CREATE TABLE expenses (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL CHECK(length(trim(name)) > 0), amount_minor INTEGER NOT NULL CHECK(amount_minor > 0), currency TEXT NOT NULL CHECK(currency IN ({currencies})), category TEXT NOT NULL CHECK(category IN ({categories})), description TEXT NOT NULL, expense_date TEXT NOT NULL, legacy_category TEXT)"""
    )


def migrate(path: Path) -> None:
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            create_schema(db)
        elif version == 1:
            db.execute("ALTER TABLE expenses RENAME TO expenses_v1")
            create_schema(db)
            aliases = {
                "food": "dining",
                "restaurant": "dining",
                "restaurants": "dining",
                "grocery": "groceries",
                "transportation": "transport",
                "rent": "housing",
                "medical": "health",
                "healthcare": "health",
                "bills": "utilities",
            }
            for row in db.execute("SELECT * FROM expenses_v1").fetchall():
                original = row["category"]
                key = original.strip().casefold()
                category = aliases.get(key, key)
                if category not in Category._value2member_map_:
                    category = "other"
                name = (row["description"].strip() or original.strip() or "Expense")[
                    :100
                ]
                db.execute(
                    "INSERT INTO expenses (id,name,amount_minor,currency,category,description,expense_date,legacy_category) VALUES (?,?,?,?,?,?,?,?)",
                    (
                        row["id"],
                        name,
                        row["amount_minor"],
                        row["currency"],
                        category,
                        row["description"],
                        utc_text(date.fromisoformat(row["expense_date"])),
                        original,
                    ),
                )
            db.execute("DROP TABLE expenses_v1")
        elif version == 2:
            db.execute("ALTER TABLE expenses RENAME TO expenses_v2")
            create_schema(db)
            db.execute("INSERT INTO expenses SELECT * FROM expenses_v2")
            db.execute("DROP TABLE expenses_v2")
        elif version != 3:
            raise RuntimeError(f"Unsupported database version: {version}")
        db.execute("PRAGMA user_version = 3")
