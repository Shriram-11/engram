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


def create_schema(db: sqlite3.Connection) -> None:
    categories = ",".join("'" + c.value + "'" for c in Category)
    currencies = ",".join("'" + c.value + "'" for c in Currency)
    db.execute(
        f"""CREATE TABLE expenses (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL CHECK(length(trim(name)) > 0), amount_minor INTEGER NOT NULL CHECK(amount_minor > 0), currency TEXT NOT NULL CHECK(currency IN ({currencies})), category TEXT NOT NULL CHECK(category IN ({categories})), description TEXT NOT NULL, expense_date TEXT NOT NULL, legacy_category TEXT)"""
    )


def create_income_schema(db: sqlite3.Connection) -> None:
    currencies = ",".join("'" + c.value + "'" for c in Currency)
    db.execute(
        f"""CREATE TABLE incomes (id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL CHECK(length(trim(source)) > 0), amount_minor INTEGER NOT NULL CHECK(amount_minor > 0), currency TEXT NOT NULL CHECK(currency IN ({currencies})), description TEXT NOT NULL, income_date TEXT NOT NULL)"""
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
        elif version in (2, 3):
            sequence = (
                db.execute(
                    "SELECT seq FROM sqlite_sequence WHERE name = 'expenses'"
                ).fetchone()
                if version == 3
                else None
            )
            db.execute(f"ALTER TABLE expenses RENAME TO expenses_v{version}")
            create_schema(db)
            db.execute(f"INSERT INTO expenses SELECT * FROM expenses_v{version}")
            db.execute(f"DROP TABLE expenses_v{version}")
            if sequence is not None:
                # Preserve IDs that have already been issued, including deleted records.
                db.execute(
                    "INSERT INTO sqlite_sequence (name, seq) SELECT 'expenses', ? "
                    "WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name = 'expenses')",
                    (sequence[0],),
                )
                db.execute(
                    "UPDATE sqlite_sequence SET seq = MAX(seq, ?) WHERE name = 'expenses'",
                    (sequence[0],),
                )
        elif version == 4:
            return
        else:
            raise RuntimeError(f"Unsupported database version: {version}")
        create_income_schema(db)
        db.execute("PRAGMA user_version = 4")
