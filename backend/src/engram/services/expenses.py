from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from engram.domain_model.dtos.expense import (
    LOCAL,
    Currency,
    CurrencyStats,
    ExpenseHistory,
    ExpenseInput,
    ExpenseOutput,
    ExpenseStats,
    MonthlyExpenseStats,
    MonthlyTotal,
    minor_units,
    utc_text,
)
from engram.domain_model.repositories.expense import ExpenseRepository
from engram.storage.database import Database



class ExpenseService:
    def __init__(self, database: Database) -> None:
        self.database = database

    @staticmethod
    def _local_month(expense: ExpenseOutput) -> str:
        return (
            datetime.fromisoformat(expense.expense_date.replace("Z", "+00:00"))
            .astimezone(LOCAL)
            .strftime("%Y-%m")
        )

    @staticmethod
    def _previous_month(month: str) -> str:
        year, number = map(int, month.split("-"))
        return f"{year - 1 if number == 1 else year:04d}-{12 if number == 1 else number - 1:02d}"

    @staticmethod
    def _average(total: int, count: int) -> int | None:
        return (
            int((Decimal(total) / count).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            if count else None
        )

    @staticmethod
    def _delta_percent(total: int, previous: int) -> float | None:
        if not previous:
            return None
        return float(
            (Decimal(total - previous) * 100 / Decimal(previous)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        )

    @staticmethod
    def _empty_stats() -> CurrencyStats:
        return CurrencyStats(
            total_minor=0, count=0, by_category={}, by_month={}, min=None,
            max=None, average_minor=None, top_category=None, monthly=[],
        )

    def _aggregate(self, expenses: list[ExpenseOutput]) -> dict[Currency, CurrencyStats]:
        result: dict[Currency, CurrencyStats] = {}
        for expense in expenses:
            if expense.currency not in result:
                result[expense.currency] = self._empty_stats()
            group = result[expense.currency]
            group.total_minor += expense.amount_minor
            group.count += 1
            group.by_category[expense.category] = (
                group.by_category.get(expense.category, 0) + expense.amount_minor
            )
            month = self._local_month(expense)
            group.by_month[month] = group.by_month.get(month, 0) + expense.amount_minor
            if group.min is None or expense.amount_minor < group.min.amount_minor:
                group.min = expense
            if group.max is None or expense.amount_minor > group.max.amount_minor:
                group.max = expense

        for group in result.values():
            group.average_minor = self._average(group.total_minor, group.count)
            group.top_category = max(group.by_category, key=group.by_category.get)
            for month, total in sorted(group.by_month.items()):
                previous = group.by_month.get(self._previous_month(month), 0)
                group.monthly.append(MonthlyTotal(
                    month=month, total_minor=total, previous_total_minor=previous,
                    delta_minor=total - previous,
                    delta_percent=self._delta_percent(total, previous),
                ))
        return result

    def _values(self, data: ExpenseInput) -> dict:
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
            item = await ExpenseRepository(session).create(self._values(data))
            return ExpenseOutput.model_validate(item)

    async def get(self, identifier: int) -> ExpenseOutput | None:
        async with self.database.sessions() as session:
            item = await ExpenseRepository(session).get(identifier)
            return ExpenseOutput.model_validate(item) if item is not None else None

    async def update(self, identifier: int, data: ExpenseInput) -> ExpenseOutput | None:
        async with self.database.sessions() as session, session.begin():
            item = await ExpenseRepository(session).update(identifier, self._values(data))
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
        return ExpenseHistory(expenses=expenses, by_currency=self._aggregate(expenses))

    async def stats(self, month: str | None = None) -> ExpenseStats | MonthlyExpenseStats:
        async with self.database.sessions() as session:
            records = await ExpenseRepository(session).history()
            expenses = [ExpenseOutput.model_validate(record) for record in records]
        all_stats = self._aggregate(expenses)
        if month is None:
            return ExpenseStats(by_currency=all_stats)
        try:
            parsed = date.fromisoformat(month + "-01")
            if parsed.strftime("%Y-%m") != month:
                raise ValueError()
        except ValueError:
            raise ValueError("Month must be YYYY-MM")
        selected = self._aggregate(
            [expense for expense in expenses if self._local_month(expense) == month]
        )
        previous_month = self._previous_month(month)
        for currency, overall in all_stats.items():
            if overall.by_month.get(previous_month, 0) and currency not in selected:
                selected[currency] = self._empty_stats()
        for currency, group in selected.items():
            previous = all_stats[currency].by_month.get(previous_month, 0)
            group.previous_total_minor = previous
            group.delta_minor = group.total_minor - previous
            group.delta_percent = self._delta_percent(group.total_minor, previous)
        return MonthlyExpenseStats(month=month, by_currency=selected)
