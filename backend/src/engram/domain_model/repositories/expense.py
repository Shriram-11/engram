from sqlite3 import Connection
from typing import Any
from engram.domain_model.models.expense import Expense

ExpenseValues = tuple[str, int, str, str, str, str]


def one(db: Connection, identifier: int) -> dict[str, Any] | None:
    row = db.execute("SELECT * FROM expenses WHERE id=?", (identifier,)).fetchone()
    return Expense(**dict(row)).as_dict() if row else None


def create(db: Connection, values: ExpenseValues) -> dict:
    cur = db.execute(
        "INSERT INTO expenses (name, amount_minor, currency, category, description, expense_date) VALUES (?,?,?,?,?,?)",
        values,
    )
    return one(db, cur.lastrowid)


def update(db: Connection, identifier: int, values: ExpenseValues) -> dict | None:
    cur = db.execute(
        "UPDATE expenses SET name=?, amount_minor=?, currency=?, category=?, description=?, expense_date=? WHERE id=?",
        (*values, identifier),
    )
    return one(db, identifier) if cur.rowcount else None


def delete(db: Connection, identifier: int) -> bool:
    return db.execute("DELETE FROM expenses WHERE id=?", (identifier,)).rowcount > 0


def history(
    db: Connection,
    start: str | None = None,
    end: str | None = None,
    category: str | None = None,
    currency: str | None = None,
    name: str | None = None,
    minimum: int | None = None,
    maximum: int | None = None,
    order: str = "desc",
) -> list[dict]:
    sql = "SELECT * FROM expenses WHERE 1=1"
    args = []
    for condition, value in [
        ("expense_date >= ?", start),
        ("expense_date < ?", end),
        ("category = ?", category),
        ("currency = ?", currency),
        ("instr(casefold(name), ?) > 0", name.casefold() if name else None),
        ("amount_minor >= ?", minimum),
        ("amount_minor <= ?", maximum),
    ]:
        if value is not None:
            sql += " AND " + condition
            args.append(value)
    direction = "ASC" if order == "asc" else "DESC"
    sql += f" ORDER BY expense_date {direction}, id {direction}"
    return [Expense(**dict(row)).as_dict() for row in db.execute(sql, args)]
