from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import text

from engram.domain_model.dtos.expense_filters import ExpenseFilters, ExpensePeriod
from engram.domain_model.dtos.finance_overview import (
    FinanceActivity,
    FinanceCurrencyOverview,
    FinanceOverview,
    FinanceTrendBucket,
    FinanceTrendGranularity,
)
from engram.domain_model.dtos.income import FinanceFilters, IncomeQuery
from engram.domain_model.expense_values import LOCAL, Category, Currency
from engram.domain_model.repositories.expense import ExpenseRepository
from engram.domain_model.repositories.income import IncomeRepository
from engram.services.expense_filters import ExpenseFilterService
from engram.storage.database import Database


class FinanceAnalyticsService:
    def __init__(
        self, database: Database, filter_service: ExpenseFilterService
    ) -> None:
        self.database = database
        self.filter_service = filter_service

    @staticmethod
    def _local_date(activity: FinanceActivity) -> date:
        return datetime.fromisoformat(activity.date).astimezone(LOCAL).date()

    @classmethod
    def _data_period(
        cls, period: ExpensePeriod, activities: list[FinanceActivity]
    ) -> ExpensePeriod:
        if period.start is not None or not activities:
            return period
        dates = [cls._local_date(activity) for activity in activities]
        return ExpensePeriod(start=min(dates), end=max(dates))

    @staticmethod
    def _granularity(period: ExpensePeriod) -> FinanceTrendGranularity:
        if period.start is None or period.end is None:
            return "day"
        days = (period.end - period.start).days + 1
        if days <= 14:
            return "day"
        if days <= 93:
            return "week"
        if days <= 366 * 5:
            return "month"
        return "year"

    @staticmethod
    def _bucket_start(day: date, granularity: FinanceTrendGranularity) -> date:
        if granularity == "year":
            return day.replace(month=1, day=1)
        if granularity == "month":
            return day.replace(day=1)
        if granularity == "week":
            return day - timedelta(days=day.weekday())
        return day

    @classmethod
    def _bucket_dates(
        cls, period: ExpensePeriod, granularity: FinanceTrendGranularity
    ) -> list[date]:
        if period.start is None or period.end is None:
            return []
        bucket = cls._bucket_start(period.start, granularity)
        final = cls._bucket_start(period.end, granularity)
        dates = [bucket]
        while bucket < final:
            if granularity == "year":
                bucket = bucket.replace(year=bucket.year + 1)
            elif granularity == "month":
                bucket = date(
                    bucket.year + (bucket.month == 12), bucket.month % 12 + 1, 1
                )
            elif granularity == "week":
                bucket += timedelta(weeks=1)
            else:
                bucket += timedelta(days=1)
            dates.append(bucket)
        return dates

    @staticmethod
    def _percent(amount: int, income: int) -> float | None:
        if income == 0:
            return None
        return float(
            (Decimal(amount) * 100 / income).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        )

    @classmethod
    def _currency_overview(
        cls,
        activities: list[FinanceActivity],
        granularity: FinanceTrendGranularity,
        bucket_dates: list[date],
    ) -> FinanceCurrencyOverview:
        trend = {bucket: FinanceTrendBucket(date=bucket) for bucket in bucket_dates}
        categories: dict[Category, int] = defaultdict(int)
        income_count = 0
        for activity in activities:
            bucket = trend[cls._bucket_start(cls._local_date(activity), granularity)]
            if activity.kind == "income":
                income_count += 1
                bucket.income_minor += activity.amount_minor
            elif activity.category == Category.investment:
                bucket.invested_minor += activity.amount_minor
            else:
                assert activity.category is not None
                categories[activity.category] += activity.amount_minor
                bucket.spending_minor += activity.amount_minor

        income = sum(bucket.income_minor for bucket in trend.values())
        spending = sum(categories.values())
        invested = sum(bucket.invested_minor for bucket in trend.values())
        remaining = income - spending - invested
        recent = sorted(
            activities,
            key=lambda item: (datetime.fromisoformat(item.date), item.kind, item.id),
            reverse=True,
        )[:8]
        return FinanceCurrencyOverview(
            income_minor=income,
            spending_minor=spending,
            invested_minor=invested,
            remaining_minor=remaining,
            spending_percent=cls._percent(spending, income),
            invested_percent=cls._percent(invested, income),
            remaining_percent=cls._percent(remaining, income),
            income_count=income_count,
            expense_count=len(activities) - income_count,
            by_category=dict(categories),
            trend=list(trend.values()),
            recent_activity=recent,
        )

    async def overview(
        self, filters: FinanceFilters, today: date | None = None
    ) -> FinanceOverview:
        resolved = self.filter_service.resolve(
            ExpenseFilters(**filters.model_dump()), today
        )
        expense_query = resolved.current_query
        income_query = IncomeQuery(
            start=expense_query.start,
            end=expense_query.end,
            currency=expense_query.currency,
        )
        activities: list[FinanceActivity] = []
        async with self.database.sessions() as session, session.begin():
            # Use a single SQLite read snapshot so both totals reflect the same ledger state.
            await session.execute(text("BEGIN"))
            for expense in await ExpenseRepository(session).history(expense_query):
                activities.append(
                    FinanceActivity(
                        id=expense.id,
                        kind="expense",
                        name=expense.name,
                        category=Category(expense.category),
                        amount_minor=expense.amount_minor,
                        currency=Currency(expense.currency),
                        date=expense.expense_date,
                    )
                )
            for income in await IncomeRepository(session).history(income_query):
                activities.append(
                    FinanceActivity(
                        id=income.id,
                        kind="income",
                        name=income.source,
                        category=None,
                        amount_minor=income.amount_minor,
                        currency=Currency(income.currency),
                        date=income.income_date,
                    )
                )

        groups: dict[Currency, list[FinanceActivity]] = defaultdict(list)
        for activity in activities:
            groups[activity.currency].append(activity)
        if filters.currency is not None:
            groups.setdefault(filters.currency, [])

        data_period = self._data_period(resolved.current_period, activities)
        granularity = self._granularity(data_period)
        buckets = self._bucket_dates(data_period, granularity)
        return FinanceOverview(
            current_period=resolved.current_period,
            granularity=granularity,
            by_currency={
                currency: self._currency_overview(
                    groups[currency], granularity, buckets
                )
                for currency in sorted(groups)
            },
        )
