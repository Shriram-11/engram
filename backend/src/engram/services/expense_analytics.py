from collections import defaultdict
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from engram.domain_model.dtos.expense import ExpenseOutput
from engram.domain_model.dtos.expense_dashboard import (
    DashboardCurrencyStats,
    ExpenseDashboard,
    ExpenseTrendBucket,
    TrendGranularity,
)
from engram.domain_model.dtos.expense_filters import ExpenseFilters, ExpensePeriod
from engram.domain_model.expense_values import LOCAL, Category, Currency
from engram.domain_model.repositories.expense import ExpenseRepository
from engram.services.expense_filters import ExpenseFilterService
from engram.storage.database import Database


class ExpenseAnalyticsService:
    def __init__(
        self,
        database: Database,
        filter_service: ExpenseFilterService,
        repository_factory: Callable[
            [AsyncSession], ExpenseRepository
        ] = ExpenseRepository,
    ) -> None:
        self.database = database
        self.filter_service = filter_service
        self._repository_factory = repository_factory

    @staticmethod
    def _local_date(expense: ExpenseOutput) -> date:
        return datetime.fromisoformat(expense.expense_date).astimezone(LOCAL).date()

    @classmethod
    def _data_period(
        cls, period: ExpensePeriod, expenses: list[ExpenseOutput]
    ) -> ExpensePeriod:
        if period.start is not None or not expenses:
            return period
        dates = [cls._local_date(expense) for expense in expenses]
        return ExpensePeriod(start=min(dates), end=max(dates))

    @staticmethod
    def _day_count(period: ExpensePeriod) -> int:
        if period.start is None or period.end is None:
            return 0
        return (period.end - period.start).days + 1

    @staticmethod
    def _granularity(days: int) -> TrendGranularity:
        if days <= 31:
            return "day"
        if days <= 366 * 5:
            return "month"
        return "year"

    @staticmethod
    def _bucket_start(day: date, granularity: TrendGranularity) -> date:
        if granularity == "year":
            return day.replace(month=1, day=1)
        if granularity == "month":
            return day.replace(day=1)
        return day

    @classmethod
    def _bucket_dates(
        cls, period: ExpensePeriod, granularity: TrendGranularity
    ) -> list[date]:
        if period.start is None or period.end is None:
            return []
        bucket = cls._bucket_start(period.start, granularity)
        final = cls._bucket_start(period.end, granularity)
        buckets = [bucket]
        while bucket < final:
            if granularity == "year":
                bucket = bucket.replace(year=bucket.year + 1)
            elif granularity == "month":
                bucket = (bucket + timedelta(days=32)).replace(day=1)
            else:
                bucket += timedelta(days=1)
            buckets.append(bucket)
        return buckets

    @classmethod
    def _currency_stats(
        cls,
        expenses: list[ExpenseOutput],
        previous: list[ExpenseOutput] | None,
        days: int,
        granularity: TrendGranularity,
        buckets: list[date],
    ) -> DashboardCurrencyStats:
        categories: dict[Category, int] = defaultdict(int)
        trend = dict.fromkeys(buckets, 0)
        for expense in expenses:
            categories[expense.category] += expense.amount_minor
            bucket = cls._bucket_start(cls._local_date(expense), granularity)
            trend[bucket] += expense.amount_minor

        total = sum(categories.values())
        stats = DashboardCurrencyStats(
            total_minor=total,
            count=len(expenses),
            average_daily_minor=(
                int(
                    (Decimal(total) / days).quantize(
                        Decimal("1"), rounding=ROUND_HALF_UP
                    )
                )
                if days
                else None
            ),
            largest_expense=max(
                expenses, key=lambda item: item.amount_minor, default=None
            ),
            by_category=dict(categories),
            trend=[
                ExpenseTrendBucket(date=bucket, total_minor=value)
                for bucket, value in trend.items()
            ],
        )
        if previous is None:
            return stats
        previous_total = sum(expense.amount_minor for expense in previous)
        delta = total - previous_total
        percent = (
            float(
                (Decimal(delta) * 100 / previous_total).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
            )
            if previous_total
            else None
        )
        return stats.model_copy(
            update={
                "previous_total_minor": previous_total,
                "delta_minor": delta,
                "delta_percent": percent,
            }
        )

    async def dashboard(
        self, filters: ExpenseFilters, today: date | None = None
    ) -> ExpenseDashboard:
        resolved = self.filter_service.resolve(filters, today)
        async with self.database.sessions() as session, session.begin():
            # SQLite's legacy transaction mode needs an explicit BEGIN for SELECT snapshots.
            await session.execute(text("BEGIN"))
            repository = self._repository_factory(session)
            current = [
                ExpenseOutput.model_validate(record)
                for record in await repository.history(resolved.current_query)
            ]
            previous = (
                [
                    ExpenseOutput.model_validate(record)
                    for record in await repository.history(resolved.comparison_query)
                ]
                if resolved.comparison_query is not None
                else []
            )

        current_groups: dict[Currency, list[ExpenseOutput]] = defaultdict(list)
        previous_groups: dict[Currency, list[ExpenseOutput]] = defaultdict(list)
        for expense in current:
            current_groups[expense.currency].append(expense)
        for expense in previous:
            previous_groups[expense.currency].append(expense)

        currencies = current_groups.keys() | previous_groups.keys()
        if filters.currency is not None:
            currencies.add(filters.currency)

        data_period = self._data_period(resolved.current_period, current)
        days = self._day_count(data_period)
        granularity = self._granularity(days)
        buckets = self._bucket_dates(data_period, granularity)
        return ExpenseDashboard(
            current_period=ExpensePeriod(
                start=resolved.current_period.start, end=resolved.current_period.end
            ),
            comparison_period=resolved.comparison_period,
            granularity=granularity,
            by_currency={
                currency: self._currency_stats(
                    current_groups[currency],
                    previous_groups[currency]
                    if resolved.comparison_period is not None
                    else None,
                    days,
                    granularity,
                    buckets,
                )
                for currency in sorted(currencies)
            },
        )
