from base64 import b64decode, urlsafe_b64encode
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from engram.domain_model.dtos.expense import (
    CurrencyStats,
    ExpenseHistory,
    ExpenseInput,
    ExpenseOutput,
    ExpenseStats,
    MonthlyExpenseStats,
    MonthlyTotal,
)
from engram.domain_model.dtos.expense_history import (
    ExpenseHistoryCursor,
    ExpenseHistoryFilters,
    ExpenseHistoryPage,
)
from engram.domain_model.dtos.expense_query import ExpenseQuery, ExpenseValues
from engram.domain_model.errors import ExpenseValidationError
from engram.domain_model.expense_values import (
    LOCAL,
    Category,
    Currency,
    minor_units,
    utc_text,
)
from engram.domain_model.repositories.expense import ExpenseRepository
from engram.services.expense_filters import ExpenseFilterService
from engram.storage.database import Database


class ExpenseService:
    def __init__(
        self,
        database: Database,
        repository_factory: Callable[
            [AsyncSession], ExpenseRepository
        ] = ExpenseRepository,
        *,
        filter_service: ExpenseFilterService | None = None,
    ) -> None:
        self.database = database
        self._repository_factory = repository_factory
        self._filter_service = filter_service or ExpenseFilterService()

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
            if count
            else None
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
            total_minor=0,
            count=0,
            by_category={},
            by_month={},
            min=None,
            max=None,
            average_minor=None,
            top_category=None,
            monthly=[],
        )

    def _aggregate(
        self, expenses: list[ExpenseOutput]
    ) -> dict[Currency, CurrencyStats]:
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
                group.monthly.append(
                    MonthlyTotal(
                        month=month,
                        total_minor=total,
                        previous_total_minor=previous,
                        delta_minor=total - previous,
                        delta_percent=self._delta_percent(total, previous),
                    )
                )
        return result

    def _values(self, data: ExpenseInput) -> ExpenseValues:
        return ExpenseValues(
            name=data.name,
            amount_minor=minor_units(data.amount),
            currency=data.currency.value,
            category=data.category.value,
            description=data.description,
            expense_date=utc_text(data.expense_date),
        )

    async def create(self, data: ExpenseInput) -> ExpenseOutput:
        return (await self.create_many([data]))[0]

    async def create_many(self, records: list[ExpenseInput]) -> list[ExpenseOutput]:
        async with self.database.sessions() as session, session.begin():
            repository = self._repository_factory(session)
            result = []
            for data in records:
                item = await repository.create(self._values(data))
                result.append(ExpenseOutput.model_validate(item))
            return result

    async def mutate_if_unchanged(
        self, before: ExpenseOutput, replacement: ExpenseInput | None
    ) -> ExpenseOutput | bool | None:
        async with self.database.sessions() as session:
            await session.execute(text("BEGIN IMMEDIATE"))
            try:
                repository = self._repository_factory(session)
                item = await repository.get(before.id)
                if item is None or ExpenseOutput.model_validate(item) != before:
                    await session.rollback()
                    return None
                if replacement is None:
                    result = await repository.delete(before.id)
                else:
                    updated = await repository.update(
                        before.id, self._values(replacement)
                    )
                    result = ExpenseOutput.model_validate(updated)
                await session.commit()
                return result
            except BaseException:
                await session.rollback()
                raise

    async def get(self, identifier: int) -> ExpenseOutput | None:
        async with self.database.sessions() as session:
            item = await self._repository_factory(session).get(identifier)
            return ExpenseOutput.model_validate(item) if item is not None else None

    async def update(self, identifier: int, data: ExpenseInput) -> ExpenseOutput | None:
        async with self.database.sessions() as session, session.begin():
            item = await self._repository_factory(session).update(
                identifier, self._values(data)
            )
            return ExpenseOutput.model_validate(item) if item is not None else None

    async def delete(self, identifier: int) -> bool:
        async with self.database.sessions() as session, session.begin():
            return await self._repository_factory(session).delete(identifier)

    async def history(
        self,
        start: date | None = None,
        end: date | None = None,
        category: Category | None = None,
        currency: Currency | None = None,
        name: str | None = None,
        min_amount: str | None = None,
        max_amount: str | None = None,
        order: Literal["asc", "desc"] = "desc",
    ) -> ExpenseHistory:
        if start and end and start > end:
            raise ExpenseValidationError("Start date must precede end date")
        try:
            low = minor_units(min_amount, True) if min_amount is not None else None
            high = minor_units(max_amount, True) if max_amount is not None else None
        except ValueError as error:
            raise ExpenseValidationError(str(error)) from error
        if low is not None and high is not None and low > high:
            raise ExpenseValidationError("Minimum amount must not exceed maximum")
        if end == date.max:
            raise ExpenseValidationError("End date is too large")
        try:
            start_utc = utc_text(start) if start else None
            end_utc = utc_text(end + timedelta(days=1)) if end else None
        except ValueError as error:
            raise ExpenseValidationError(str(error)) from error
        async with self.database.sessions() as session:
            records = await self._repository_factory(session).history(
                ExpenseQuery(
                    start=start_utc,
                    end=end_utc,
                    category=category,
                    currency=currency,
                    name=name.strip() if name else None,
                    minimum=low,
                    maximum=high,
                    order=order,
                )
            )
            expenses = [ExpenseOutput.model_validate(record) for record in records]
        return ExpenseHistory(expenses=expenses, by_currency=self._aggregate(expenses))

    @staticmethod
    def _decode_cursor(cursor: str) -> ExpenseHistoryCursor:
        try:
            decoded = b64decode(cursor, altchars=b"-_", validate=True)
            return ExpenseHistoryCursor.model_validate_json(decoded)
        except ValueError as error:
            raise ExpenseValidationError("Invalid history cursor") from error

    async def history_page(self, filters: ExpenseHistoryFilters) -> ExpenseHistoryPage:
        resolved = self._filter_service.resolve(filters)
        query = resolved.current_query.model_copy(update={"order": filters.order})
        after = (
            self._decode_cursor(filters.cursor) if filters.cursor is not None else None
        )
        async with self.database.sessions() as session, session.begin():
            # SQLite's legacy transaction mode does not begin a transaction on SELECT.
            await session.execute(text("BEGIN"))
            repository = self._repository_factory(session)
            total = await repository.history_count(query)
            records = await repository.history_page(query, filters.limit + 1, after)
            expenses = [
                ExpenseOutput.model_validate(record)
                for record in records[: filters.limit]
            ]
        next_cursor = None
        if len(records) > filters.limit:
            last = expenses[-1]
            cursor = ExpenseHistoryCursor(expense_date=last.expense_date, id=last.id)
            next_cursor = urlsafe_b64encode(cursor.model_dump_json().encode()).decode()
        return ExpenseHistoryPage(
            expenses=expenses, total_count=total, next_cursor=next_cursor
        )

    async def stats(
        self, month: str | None = None
    ) -> ExpenseStats | MonthlyExpenseStats:
        async with self.database.sessions() as session:
            records = await self._repository_factory(session).history()
            expenses = [ExpenseOutput.model_validate(record) for record in records]
        all_stats = self._aggregate(expenses)
        if month is None:
            return ExpenseStats(by_currency=all_stats)
        try:
            parsed = date.fromisoformat(month + "-01")
            if parsed.strftime("%Y-%m") != month:
                raise ValueError()
        except ValueError:
            raise ExpenseValidationError("Month must be YYYY-MM")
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
