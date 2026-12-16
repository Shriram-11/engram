from datetime import date
from decimal import Decimal
from pathlib import Path
from engram.storage.sqlite import connect
from engram.domain_model.repositories import expense as repo
from engram.domain_model.dtos.expense import ExpenseInput


class ExpenseService:
    def __init__(self, path: Path) -> None:
        self.path = path

    def values(self, data: ExpenseInput) -> tuple:
        return (
            int(Decimal(data.amount) * 100),
            "INR",
            data.category,
            data.description,
            data.expense_date.isoformat(),
        )

    def create(self, data: ExpenseInput) -> dict:
        with connect(self.path) as db:
            return repo.create(db, self.values(data))

    def get(self, identifier: int) -> dict | None:
        with connect(self.path) as db:
            return repo.one(db, identifier)

    def update(self, identifier: int, data: ExpenseInput) -> dict | None:
        with connect(self.path) as db:
            return repo.update(db, identifier, self.values(data))

    def delete(self, identifier: int) -> bool:
        with connect(self.path) as db:
            return repo.delete(db, identifier)

    def history(
        self, start: date | None, end: date | None, category: str | None
    ) -> dict:
        if start and end and start > end:
            raise ValueError("Start date must precede end date")
        with connect(self.path) as db:
            rows = repo.history(
                db,
                start.isoformat() if start else None,
                end.isoformat() if end else None,
                category.strip() if category else None,
            )
        categories: dict[str, int] = {}
        months: dict[str, int] = {}
        for row in rows:
            key = row["category"].casefold()
            categories[key] = categories.get(key, 0) + row["amount_minor"]
            month = row["expense_date"][:7]
            months[month] = months.get(month, 0) + row["amount_minor"]
        return {
            "expenses": rows,
            "total_minor": sum(x["amount_minor"] for x in rows),
            "by_category": categories,
            "by_month": months,
            "currency": "INR",
        }
