from sqlite3 import Connection
from typing import Any

from engram.domain_model.models.expense import Expense

ExpenseValues = tuple[int, str, str, str, str]


def one(db: Connection, identifier: int) -> dict[str, Any] | None:
    row = db.execute("SELECT * FROM expenses WHERE id = ?", (identifier,)).fetchone()
    return Expense(**dict(row)).as_dict() if row else None


def create(db: Connection, values: ExpenseValues) -> dict[str, Any] | None:
    cur = db.execute(
        "INSERT INTO expenses (amount_minor, currency, category, description, expense_date) VALUES (?, ?, ?, ?, ?)",
        values,
    )
    return one(db, cur.lastrowid)


def update(
    db: Connection, identifier: int, values: ExpenseValues
) -> dict[str, Any] | None:
    cur = db.execute(
        "UPDATE expenses SET amount_minor=?, currency=?, category=?, description=?, expense_date=? WHERE id=?",
        (*values, identifier),
    )
    return one(db, identifier) if cur.rowcount else None


def delete(db: Connection, identifier: int) -> bool:
    return db.execute("DELETE FROM expenses WHERE id=?", (identifier,)).rowcount > 0


def history(
    db: Connection, start: str | None, end: str | None, category: str | None
) -> list[dict[str, Any]]:
    sql = "SELECT * FROM expenses WHERE 1=1"
    args = []
    for column, operator, value in (
        ("expense_date", ">=", start),
        ("expense_date", "<=", end),
        ("category", "=", category),
    ):
        if value is not None:
            sql += f" AND {column} {operator} ?" + (
                " COLLATE CASEFOLD" if column == "category" else ""
            )
            args.append(value)
    sql += " ORDER BY expense_date DESC, id DESC"
    return [Expense(**dict(row)).as_dict() for row in db.execute(sql, args)]
