import asyncio
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, closing
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from engram.domain_model.dtos.expense import ExpenseInput
from engram.domain_model.dtos.expense_query import ExpenseQuery
from engram.domain_model.dtos.income import FinanceFilters, IncomeInput
from engram.domain_model.expense_values import LOCAL
from engram.domain_model.models.expense import Expense
from engram.domain_model.repositories.expense import ExpenseRepository
from engram.main import create_app
from engram.services import expense_filters
from engram.services.expense_filters import ExpenseFilterService
from engram.services.expenses import ExpenseService
from engram.services.finance_analytics import FinanceAnalyticsService
from engram.services.income import IncomeService
from engram.storage.database import Database
from engram.storage.sqlite import migrate


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch: pytest.MonkeyPatch) -> None:
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz: timezone | None = None) -> datetime:
            assert tz == LOCAL
            return datetime(2026, 1, 16, 12, tzinfo=LOCAL)

    monkeypatch.setattr(expense_filters, "datetime", FixedClock)


@asynccontextmanager
async def client_for(tmp_path: Path) -> AsyncIterator[AsyncClient]:
    app = create_app(tmp_path / "finance.db")
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        yield client


async def add_income(client: AsyncClient, **changes: str) -> None:
    response = await client.post(
        "/api/incomes",
        json={
            "source": "Salary",
            "amount": "800",
            "income_date": "2026-01-01",
            **changes,
        },
    )
    assert response.status_code == 201, response.text


async def add_expense(client: AsyncClient, **changes: str) -> None:
    response = await client.post(
        "/api/expenses",
        json={
            "name": "Rent",
            "amount": "340",
            "category": "housing",
            "expense_date": "2026-01-02",
            **changes,
        },
    )
    assert response.status_code == 201, response.text


async def overview(client: AsyncClient, **params: str) -> dict:
    response = await client.get("/api/finance/overview", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_overview_allocations_period_and_currency(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with client_for(tmp_path) as client:
            await add_income(client, income_date="2025-12-31T18:30:00Z")
            await add_expense(client)
            await add_expense(
                client,
                name="Fund",
                amount="180",
                category="investment",
                expense_date="2026-01-03",
            )
            await add_income(client, amount="999", income_date="2025-12-31T18:29:59Z")
            await add_expense(client, amount="999", expense_date="2026-01-16T18:30:00Z")
            await add_income(client, currency="USD", amount="2")
            await add_expense(client, currency="USD", amount="3")
            await add_income(client, currency="EUR", amount="32")
            await add_expense(client, currency="EUR", amount="1")
            await add_expense(client, currency="GBP", amount="5", category="investment")

            result = await overview(client)
            assert result["current_period"] == {
                "start": "2026-01-01",
                "end": "2026-01-16",
            }
            assert result["granularity"] == "week"
            assert set(result["by_currency"]) == {"INR", "USD", "EUR", "GBP"}
            inr = result["by_currency"]["INR"]
            assert (
                inr["income_minor"],
                inr["spending_minor"],
                inr["invested_minor"],
                inr["remaining_minor"],
            ) == (80000, 34000, 18000, 28000)
            assert (
                inr["spending_percent"],
                inr["invested_percent"],
                inr["remaining_percent"],
            ) == (42.5, 22.5, 35.0)
            assert (inr["income_count"], inr["expense_count"]) == (1, 2)
            assert inr["by_category"] == {"housing": 34000}
            assert inr["trend"] == [
                {
                    "date": "2025-12-29",
                    "income_minor": 80000,
                    "spending_minor": 34000,
                    "invested_minor": 18000,
                },
                {
                    "date": "2026-01-05",
                    "income_minor": 0,
                    "spending_minor": 0,
                    "invested_minor": 0,
                },
                {
                    "date": "2026-01-12",
                    "income_minor": 0,
                    "spending_minor": 0,
                    "invested_minor": 0,
                },
            ]
            assert inr["recent_activity"] == [
                {
                    "id": 2,
                    "kind": "expense",
                    "name": "Fund",
                    "category": "investment",
                    "amount_minor": 18000,
                    "currency": "INR",
                    "date": "2026-01-02T18:30:00.000000Z",
                },
                {
                    "id": 1,
                    "kind": "expense",
                    "name": "Rent",
                    "category": "housing",
                    "amount_minor": 34000,
                    "currency": "INR",
                    "date": "2026-01-01T18:30:00.000000Z",
                },
                {
                    "id": 1,
                    "kind": "income",
                    "name": "Salary",
                    "category": None,
                    "amount_minor": 80000,
                    "currency": "INR",
                    "date": "2025-12-31T18:30:00.000000Z",
                },
            ]

            usd = result["by_currency"]["USD"]
            assert (
                usd["remaining_minor"],
                usd["remaining_percent"],
                usd["spending_percent"],
            ) == (-100, -50.0, 150.0)
            eur = result["by_currency"]["EUR"]
            assert (eur["spending_percent"], eur["remaining_percent"]) == (3.13, 96.88)
            gbp = result["by_currency"]["GBP"]
            assert (
                gbp["income_minor"],
                gbp["spending_minor"],
                gbp["invested_minor"],
                gbp["remaining_minor"],
            ) == (0, 0, 500, -500)
            assert (
                gbp["spending_percent"],
                gbp["invested_percent"],
                gbp["remaining_percent"],
            ) == (None, None, None)
            assert gbp["by_category"] == {}

            filtered = await overview(
                client,
                period="custom",
                start="2026-01-02",
                end="2026-01-03",
                currency="INR",
            )
            assert filtered["granularity"] == "day"
            assert set(filtered["by_currency"]) == {"INR"}
            assert filtered["by_currency"]["INR"]["income_minor"] == 0
            assert filtered["by_currency"]["INR"]["remaining_minor"] == -52000
            assert filtered["by_currency"]["INR"]["trend"] == [
                {
                    "date": "2026-01-02",
                    "income_minor": 0,
                    "spending_minor": 34000,
                    "invested_minor": 0,
                },
                {
                    "date": "2026-01-03",
                    "income_minor": 0,
                    "spending_minor": 0,
                    "invested_minor": 18000,
                },
            ]

    asyncio.run(exercise())


def test_empty_currency_longer_trends_and_invalid_filters(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with client_for(tmp_path) as client:
            result = await overview(client, period="all_time")
            assert result == {
                "current_period": {"start": None, "end": None},
                "granularity": "day",
                "by_currency": {},
            }
            result = await overview(
                client,
                currency="USD",
                period="custom",
                start="2026-01-01",
                end="2026-01-02",
            )
            assert result["by_currency"]["USD"] == {
                "income_minor": 0,
                "spending_minor": 0,
                "invested_minor": 0,
                "remaining_minor": 0,
                "spending_percent": None,
                "invested_percent": None,
                "remaining_percent": None,
                "income_count": 0,
                "expense_count": 0,
                "by_category": {},
                "recent_activity": [],
                "trend": [
                    {
                        "date": day,
                        "income_minor": 0,
                        "spending_minor": 0,
                        "invested_minor": 0,
                    }
                    for day in ("2026-01-01", "2026-01-02")
                ],
            }
            await add_income(client, income_date="2019-12-31")
            await add_expense(client, expense_date="2026-01-01")
            result = await overview(client, period="all_time")
            assert result["granularity"] == "year"
            assert result["current_period"] == {"start": None, "end": None}
            assert [row["date"] for row in result["by_currency"]["INR"]["trend"]] == [
                f"{year}-01-01" for year in range(2019, 2027)
            ]
            result = await overview(
                client, period="custom", start="2025-09-15", end="2026-01-02"
            )
            assert result["granularity"] == "month"
            assert [row["date"] for row in result["by_currency"]["INR"]["trend"]] == [
                "2025-09-01",
                "2025-10-01",
                "2025-11-01",
                "2025-12-01",
                "2026-01-01",
            ]
            for params in (
                {"period": "custom"},
                {"period": "this_month", "start": "2026-01-01"},
                {"currency": "XYZ"},
                {"period": "custom", "start": "2026-01-03", "end": "2026-01-01"},
            ):
                assert (
                    await client.get("/api/finance/overview", params=params)
                ).status_code == 422

    asyncio.run(exercise())


def test_recent_activity_is_bounded_and_includes_both_kinds(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with client_for(tmp_path) as client:
            for day in range(1, 6):
                when = f"2026-01-{day:02d}"
                await add_income(client, amount="1", income_date=when)
                await add_expense(client, amount="1", expense_date=when)
            result = await overview(client, period="all_time")
            recent = result["by_currency"]["INR"]["recent_activity"]
            assert [(item["kind"], item["id"]) for item in recent] == [
                (kind, identifier)
                for identifier in range(5, 1, -1)
                for kind in ("income", "expense")
            ]
            assert (
                result["by_currency"]["INR"]["income_count"],
                result["by_currency"]["INR"]["expense_count"],
            ) == (5, 5)

    asyncio.run(exercise())


def test_overview_uses_one_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "snapshot.db"
    migrate(path)
    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    database = Database(path)
    writer = IncomeService(database)
    original = ExpenseRepository.history
    inserted_between_reads = False

    async def history(
        self: ExpenseRepository, filters: ExpenseQuery | None = None
    ) -> list[Expense]:
        nonlocal inserted_between_reads
        records = await original(self, filters)
        if not inserted_between_reads:
            inserted_between_reads = True
            await writer.create(
                IncomeInput(source="Pay", amount="8", income_date="2026-01-02")
            )
        return records

    monkeypatch.setattr(ExpenseRepository, "history", history)

    async def exercise() -> None:
        try:
            await ExpenseService(database).create(
                ExpenseInput(
                    name="Rent",
                    category="housing",
                    amount="3",
                    expense_date="2026-01-01",
                )
            )
            service = FinanceAnalyticsService(database, ExpenseFilterService())
            first = await service.overview(FinanceFilters(), date(2026, 1, 16))
            assert first.by_currency["INR"].income_minor == 0
            assert first.by_currency["INR"].remaining_minor == -300
            second = await service.overview(FinanceFilters(), date(2026, 1, 16))
            assert second.by_currency["INR"].income_minor == 800
            assert second.by_currency["INR"].remaining_minor == 500
        finally:
            await database.close()

    asyncio.run(exercise())
