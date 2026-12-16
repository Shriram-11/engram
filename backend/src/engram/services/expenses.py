from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from engram.domain_model.dtos.expense import (
    LOCAL,
    ExpenseHistory,
    ExpenseInput,
    ExpenseOutput,
    ExpenseStats,
    MonthlyExpenseStats,
    minor_units,
    utc_text,
)
from engram.domain_model.repositories.expense import ExpenseRepository
from engram.storage.database import Database


def local_month(row):
    return (
        datetime.fromisoformat(row["expense_date"].replace("Z", "+00:00"))
        .astimezone(LOCAL)
        .strftime("%Y-%m")
    )


def previous_month(month):
    year, number = map(int, month.split("-"))
    return f"{year - 1 if number == 1 else year:04d}-{12 if number == 1 else number - 1:02d}"


def average(total, count):
    return (
        int((Decimal(total) / count).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        if count
        else None
    )


def aggregate(rows):
    result = {}
    for row in rows:
        group = result.setdefault(
            row["currency"],
            {
                "total_minor": 0,
                "count": 0,
                "by_category": {},
                "by_month": {},
                "min": None,
                "max": None,
            },
        )
        amount = row["amount_minor"]
        group["total_minor"] += amount
        group["count"] += 1
        category = row["category"]
        group["by_category"][category] = group["by_category"].get(category, 0) + amount
        month = local_month(row)
        group["by_month"][month] = group["by_month"].get(month, 0) + amount
        if group["min"] is None or amount < group["min"]["amount_minor"]:
            group["min"] = row
        if group["max"] is None or amount > group["max"]["amount_minor"]:
            group["max"] = row
    for group in result.values():
        group["average_minor"] = average(group["total_minor"], group["count"])
        group["top_category"] = max(group["by_category"], key=group["by_category"].get)
        group["monthly"] = []
        for month, total in sorted(group["by_month"].items()):
            prior = group["by_month"].get(previous_month(month), 0)
            group["monthly"].append(
                {
                    "month": month,
                    "total_minor": total,
                    "previous_total_minor": prior,
                    "delta_minor": total - prior,
                    "delta_percent": float(
                        (Decimal(total - prior) * 100 / Decimal(prior)).quantize(
                            Decimal("0.01"), rounding=ROUND_HALF_UP
                        )
                    )
                    if prior
                    else None,
                }
            )
    return result


class ExpenseService:
    def __init__(self, database: Database) -> None:
        self.database = database

    def values(self, data: ExpenseInput) -> dict:
        return {
            "name": data.name,
            "amount_minor": minor_units(data.amount),
            "currency": data.currency.value,
            "category": data.category.value,
            "description": data.description,
            "expense_date": utc_text(data.expense_date),
        }

    async def create(self, data: ExpenseInput) -> ExpenseOutput:
        async with self.database.sessions() as session, session.begin():
            item = await ExpenseRepository(session).create(self.values(data))
            return ExpenseOutput.model_validate(item)

    async def get(self, identifier: int) -> ExpenseOutput | None:
        async with self.database.sessions() as session:
            item = await ExpenseRepository(session).get(identifier)
            return ExpenseOutput.model_validate(item) if item is not None else None

    async def update(self, identifier: int, data: ExpenseInput) -> ExpenseOutput | None:
        async with self.database.sessions() as session, session.begin():
            item = await ExpenseRepository(session).update(identifier, self.values(data))
            return ExpenseOutput.model_validate(item) if item is not None else None

    async def delete(self, identifier: int) -> bool:
        async with self.database.sessions() as session, session.begin():
            return await ExpenseRepository(session).delete(identifier)

    async def history(
        self,
        start=None,
        end=None,
        category=None,
        currency=None,
        name=None,
        min_amount=None,
        max_amount=None,
        order="desc",
    ) -> ExpenseHistory:
        if start and end and start > end:
            raise ValueError("Start date must precede end date")
        low = minor_units(min_amount, True) if min_amount is not None else None
        high = minor_units(max_amount, True) if max_amount is not None else None
        if low is not None and high is not None and low > high:
            raise ValueError("Minimum amount must not exceed maximum")
        if end == date.max:
            raise ValueError("End date is too large")
        async with self.database.sessions() as session:
            records = await ExpenseRepository(session).history(
                utc_text(start) if start else None,
                utc_text(end + timedelta(days=1)) if end else None,
                category,
                currency,
                name.strip() if name else None,
                low,
                high,
                order,
            )
            expenses = [ExpenseOutput.model_validate(record) for record in records]
        rows = [expense.model_dump(mode="json") for expense in expenses]
        return ExpenseHistory(expenses=expenses, by_currency=aggregate(rows))

    async def stats(self, month: str | None = None) -> ExpenseStats | MonthlyExpenseStats:
        async with self.database.sessions() as session:
            records = await ExpenseRepository(session).history()
            expenses = [ExpenseOutput.model_validate(record) for record in records]
        rows = [expense.model_dump(mode="json") for expense in expenses]
        all_stats = aggregate(rows)
        if month is None:
            return ExpenseStats(by_currency=all_stats)
        try:
            parsed = date.fromisoformat(month + "-01")
            if parsed.strftime("%Y-%m") != month:
                raise ValueError()
        except ValueError:
            raise ValueError("Month must be YYYY-MM")
        selected = aggregate([row for row in rows if local_month(row) == month])
        for currency, overall in all_stats.items():
            if (
                overall["by_month"].get(previous_month(month), 0)
                and currency not in selected
            ):
                selected[currency] = {
                    "total_minor": 0,
                    "count": 0,
                    "average_minor": None,
                    "min": None,
                    "max": None,
                    "by_category": {},
                    "by_month": {},
                    "monthly": [],
                    "top_category": None,
                }
        for currency, group in selected.items():
            previous = all_stats[currency]["by_month"].get(previous_month(month), 0)
            group["previous_total_minor"] = previous
            group["delta_minor"] = group["total_minor"] - previous
            group["delta_percent"] = (
                float(
                    (Decimal(group["delta_minor"]) * 100 / Decimal(previous)).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                )
                if previous
                else None
            )
        return MonthlyExpenseStats(month=month, by_currency=selected)
