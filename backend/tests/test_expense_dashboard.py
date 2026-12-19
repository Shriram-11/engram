import asyncio
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from httpx import ASGITransport, AsyncClient

from engram.domain_model.dtos.expense import ExpenseInput
from engram.domain_model.dtos.expense_filters import ExpenseFilters
from engram.domain_model.dtos.expense_query import ExpenseQuery
from engram.domain_model.models.expense import Expense
from engram.domain_model.repositories.expense import ExpenseRepository
from engram.main import create_app
from engram.services.expense_analytics import ExpenseAnalyticsService
from engram.services.expense_filters import ExpenseFilterService
from engram.services.expenses import ExpenseService
from engram.storage.database import Database
from engram.storage.sqlite import migrate


def expense(
    amount: str,
    when: str,
    currency: str = "INR",
    category: str = "dining",
    name: str = "Lunch",
    description: str = "",
) -> ExpenseInput:
    return ExpenseInput(
        name=name,
        amount=amount,
        category=category,
        currency=currency,
        expense_date=when,
        description=description,
    )


def test_weekly_metrics_and_prior_only_currencies(tmp_path: Path) -> None:
    path = tmp_path / "weekly.db"
    migrate(path)
    database = Database(path)

    async def exercise() -> None:
        try:
            rows = await ExpenseService(database).create_many(
                [
                    expense("10.01", "2026-01-04T18:30:00Z"),
                    expense("5", "2026-01-07T18:29:59Z", category="groceries"),
                    expense("10", "2025-12-31"),
                    expense("0.01", "2026-01-06", currency="USD"),
                    expense("3", "2025-12-29", currency="EUR"),
                    expense("100", "2026-01-07T18:30:00Z"),
                    expense("100", "2026-01-04T18:29:59Z"),
                    expense("100", "2025-12-28T18:29:59Z"),
                ]
            )
            service = ExpenseAnalyticsService(database, ExpenseFilterService())
            result = await service.dashboard(ExpenseFilters(), date(2026, 1, 7))
            assert result.current_period.start == date(2026, 1, 5)
            assert result.current_period.end == date(2026, 1, 7)
            assert result.comparison_period.start == date(2025, 12, 29)
            assert result.comparison_period.end == date(2025, 12, 31)
            assert result.granularity == "day"
            assert set(result.by_currency) == {"INR", "USD", "EUR"}
            inr = result.by_currency["INR"]
            assert inr.total_minor == 1501
            assert inr.count == 2
            assert inr.average_daily_minor == 500
            assert inr.largest_expense == rows[0]
            assert inr.by_category == {"dining": 1001, "groceries": 500}
            assert [(bucket.date, bucket.total_minor) for bucket in inr.trend] == [
                (date(2026, 1, 5), 1001),
                (date(2026, 1, 6), 0),
                (date(2026, 1, 7), 500),
            ]
            assert inr.previous_total_minor == 1000
            assert inr.delta_minor == 501
            assert inr.delta_percent == 50.1
            usd = result.by_currency["USD"]
            assert usd.total_minor == 1
            assert usd.previous_total_minor == 0
            assert usd.delta_minor == 1
            assert usd.delta_percent is None
            eur = result.by_currency["EUR"]
            assert eur.total_minor == eur.count == eur.average_daily_minor == 0
            assert eur.largest_expense is None
            assert eur.by_category == {}
            assert [bucket.total_minor for bucket in eur.trend] == [0, 0, 0]
            assert eur.previous_total_minor == 300
            assert eur.delta_minor == -300
            assert eur.delta_percent == -100.0
        finally:
            await database.close()

    asyncio.run(exercise())


def test_month_comparison_and_empty_dashboard(tmp_path: Path) -> None:
    path = tmp_path / "monthly.db"
    migrate(path)
    database = Database(path)

    async def exercise() -> None:
        try:
            service = ExpenseAnalyticsService(database, ExpenseFilterService())
            filters = ExpenseFilters(period="this_month")
            today = date(2024, 3, 30)
            empty = await service.dashboard(filters, today)
            assert empty.by_currency == {}
            specified = await service.dashboard(
                ExpenseFilters(period="this_month", currency="INR"), today
            )
            inr = specified.by_currency["INR"]
            assert inr.count == inr.total_minor == inr.average_daily_minor == 0
            assert inr.previous_total_minor == inr.delta_minor == 0
            assert inr.delta_percent is None
            assert len(inr.trend) == 30
            await ExpenseService(database).create_many(
                [
                    expense("30", "2024-03-30"),
                    expense("7", "2024-02-29"),
                    expense("100", "2024-03-31"),
                    expense("100", "2024-01-31"),
                ]
            )
            result = await service.dashboard(filters, today)
            assert result.comparison_period.end == date(2024, 2, 29)
            assert result.granularity == "day"
            inr = result.by_currency["INR"]
            assert inr.total_minor == 3000 and inr.previous_total_minor == 700
            assert inr.average_daily_minor == 100
            assert inr.delta_percent == 328.57
            assert [bucket.total_minor for bucket in inr.trend] == [0] * 29 + [3000]
        finally:
            await database.close()

    asyncio.run(exercise())


def test_all_time_and_long_trend_buckets(tmp_path: Path) -> None:
    path = tmp_path / "long.db"
    migrate(path)
    database = Database(path)

    async def exercise() -> None:
        try:
            await ExpenseService(database).create_many(
                [
                    expense("1.01", "2020-01-02"),
                    expense("300", "2026-01-01"),
                    expense("300", "2026-02-02"),
                    expense("32", "2026-02-02", currency="USD"),
                ]
            )
            service = ExpenseAnalyticsService(database, ExpenseFilterService())
            monthly = await service.dashboard(
                ExpenseFilters(period="custom", start="2026-01-01", end="2026-03-01")
            )
            assert monthly.granularity == "month"
            assert [
                (bucket.date, bucket.total_minor)
                for bucket in monthly.by_currency["INR"].trend
            ] == [
                (date(2026, 1, 1), 30000),
                (date(2026, 2, 1), 30000),
                (date(2026, 3, 1), 0),
            ]
            result = await service.dashboard(ExpenseFilters(period="all_time"))
            assert result.current_period.start is result.current_period.end is None
            assert result.comparison_period is None
            assert result.granularity == "year"
            inr = result.by_currency["INR"]
            assert inr.total_minor == 60101
            assert [bucket.date for bucket in inr.trend] == [
                date(year, 1, 1) for year in range(2020, 2027)
            ]
            assert [bucket.total_minor for bucket in inr.trend] == [
                101,
                0,
                0,
                0,
                0,
                0,
                60000,
            ]
            assert inr.average_daily_minor == 27
            assert result.by_currency["USD"].average_daily_minor == 1
            serialized = result.model_dump(exclude_unset=True)
            assert "previous_total_minor" not in serialized["by_currency"]["INR"]
            assert "delta_minor" not in serialized["by_currency"]["INR"]
            assert "delta_percent" not in serialized["by_currency"]["INR"]

            rounded = await service.dashboard(
                ExpenseFilters(period="custom", start="2020-01-01", end="2020-01-02")
            )
            assert rounded.by_currency["INR"].average_daily_minor == 51
        finally:
            await database.close()

    asyncio.run(exercise())


def test_dashboard_uses_one_read_snapshot(tmp_path: Path) -> None:
    path = tmp_path / "snapshot.db"
    migrate(path)
    # WAL permits the synthetic writer to commit while the reader's snapshot is open.
    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    database = Database(path)
    writer = ExpenseService(database)
    inserted_between_reads = False

    class ConcurrentWriteRepository(ExpenseRepository):
        async def history(self, filters: ExpenseQuery | None = None) -> list[Expense]:
            nonlocal inserted_between_reads
            records = await super().history(filters)
            if not inserted_between_reads:
                inserted_between_reads = True
                await writer.create(expense("7", "2025-12-30"))
            return records

    async def exercise() -> None:
        try:
            await writer.create(expense("1", "2026-01-05"))
            service = ExpenseAnalyticsService(
                database, ExpenseFilterService(), ConcurrentWriteRepository
            )
            filters = ExpenseFilters()
            today = date(2026, 1, 7)
            first = await service.dashboard(filters, today)
            assert first.by_currency["INR"].previous_total_minor == 0
            second = await service.dashboard(filters, today)
            assert second.by_currency["INR"].previous_total_minor == 700
        finally:
            await database.close()

    asyncio.run(exercise())


def test_dashboard_http_filters_and_validation(tmp_path: Path) -> None:
    app = create_app(tmp_path / "http.db")

    async def exercise() -> None:
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client,
        ):
            for item in [
                expense("5", "2026-01-01", name="Straße"),
                expense("10", "2026-01-02", description="STRASSE"),
                expense("12", "2026-01-01", name="Straße"),
                expense("5", "2026-01-01", name="Straße", currency="USD"),
                expense("5", "2026-01-01", name="Straße", category="shopping"),
                expense("5", "2026-01-01", name="Other"),
                expense("6", "2025-12-30", description="Straße"),
            ]:
                response = await client.post(
                    "/api/expenses", json=item.model_dump(mode="json")
                )
                assert response.status_code == 201
            response = await client.get(
                "/api/expenses/dashboard",
                params={
                    "period": "custom",
                    "start": "2026-01-01",
                    "end": "2026-01-02",
                    "category": "dining",
                    "currency": "INR",
                    "min_amount": "5",
                    "max_amount": "10",
                    "search": "strasse",
                },
            )
            assert response.status_code == 200, response.text
            data = response.json()
            assert data["current_period"] == {
                "start": "2026-01-01",
                "end": "2026-01-02",
            }
            assert data["comparison_period"] == {
                "start": "2025-12-30",
                "end": "2025-12-31",
            }
            assert set(data["by_currency"]) == {"INR"}
            inr = data["by_currency"]["INR"]
            assert inr["total_minor"] == 1500 and inr["count"] == 2
            assert inr["previous_total_minor"] == 600
            assert inr["average_daily_minor"] == 750
            assert inr["trend"] == [
                {"date": "2026-01-01", "total_minor": 500},
                {"date": "2026-01-02", "total_minor": 1000},
            ]
            response = await client.get("/api/expenses/dashboard")
            assert response.status_code == 200
            response = await client.get(
                "/api/expenses/dashboard", params={"period": "all_time"}
            )
            assert response.status_code == 200
            assert response.json()["comparison_period"] is None
            assert response.json()["current_period"] == {"start": None, "end": None}
            assert "previous_total_minor" not in response.json()["by_currency"]["INR"]
            for params in [
                {"period": "invalid"},
                {"period": "custom", "start": "2026-01-01"},
                {"period": "custom", "start": "2026-02-30", "end": "2026-03-01"},
                {"min_amount": "1.001"},
                {"start": "2026-01-01"},
            ]:
                response = await client.get("/api/expenses/dashboard", params=params)
                assert response.status_code == 422

    asyncio.run(exercise())
