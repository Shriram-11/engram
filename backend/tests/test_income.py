import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from engram.domain_model.expense_values import LOCAL
from engram.main import create_app
from engram.services import expense_filters


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch: pytest.MonkeyPatch) -> None:
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz: timezone | None = None) -> datetime:
            assert tz == LOCAL
            return datetime(2026, 1, 7, 12, tzinfo=LOCAL)

    monkeypatch.setattr(expense_filters, "datetime", FixedClock)


@asynccontextmanager
async def client_for(tmp_path: Path) -> AsyncIterator[AsyncClient]:
    app = create_app(tmp_path / "income.db")
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://example.test"
        ) as client:
            yield client


def data(**changes: object) -> dict[str, object]:
    return {
        "source": "Salary",
        "amount": "1250.25",
        "income_date": "2026-01-05",
        **changes,
    }


async def add_income(client: AsyncClient, **changes: object) -> int:
    response = await client.post("/api/incomes", json=data(**changes))
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def history(client: AsyncClient, **params: str) -> list[int]:
    response = await client.get("/api/incomes", params=params)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["total_count"] == len(result["incomes"])
    return [income["id"] for income in result["incomes"]]


def test_income_crud_and_reopening(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with client_for(tmp_path) as client:
            identifier = await add_income(
                client, source=" Salary ", description=" Pay "
            )
            item = (await client.get(f"/api/incomes/{identifier}")).json()
            assert item == {
                "id": identifier,
                "source": "Salary",
                "amount_minor": 125025,
                "currency": "INR",
                "income_date": "2026-01-04T18:30:00.000000Z",
                "description": "Pay",
            }

        async with client_for(tmp_path) as client:
            url = f"/api/incomes/{identifier}"
            assert (await client.get(url)).json() == item
            response = await client.put(
                url,
                json=data(
                    source="Refund",
                    amount="12.34",
                    currency="USD",
                    income_date="2026-01-05T12:40:00+05:30",
                ),
            )
            assert response.status_code == 200, response.text
            updated = {
                "id": identifier,
                "source": "Refund",
                "amount_minor": 1234,
                "currency": "USD",
                "income_date": "2026-01-05T07:10:00.000000Z",
                "description": "",
            }
            assert response.json() == updated
            invalid = await client.put(url, json=data(amount="-1"))
            assert invalid.status_code == 422

        async with client_for(tmp_path) as client:
            assert (await client.get(url)).json() == updated
            response = await client.delete(url)
            assert response.status_code == 204
            assert response.content == b""

        async with client_for(tmp_path) as client:
            assert (await client.get(url)).status_code == 404
            assert (await client.put(url, json=data())).status_code == 404
            assert (await client.delete(url)).status_code == 404
            assert await history(client, period="all_time") == []
            assert await add_income(client) > identifier

    asyncio.run(exercise())


def test_income_history_periods_search_and_order(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with client_for(tmp_path) as client:
            old = await add_income(client, income_date="2025-12-31")
            a = await add_income(client, income_date="2026-01-04")
            b = await add_income(client, source="Straße")
            c = await add_income(client, description="Straße")
            d = await add_income(
                client,
                income_date="2026-01-05T18:29:59Z",
                description="straße",
                currency="USD",
            )
            e = await add_income(client, income_date="2026-01-05T18:30:00Z")
            f = await add_income(client, income_date="2026-01-08")
            assert await history(client) == [e, d, c, b, a]
            assert await history(client, period="this_week") == [e, d, c, b]
            assert await history(client, period="last_week") == [a, old]
            assert await history(client, period="all_time") == [f, e, d, c, b, a, old]
            assert await history(
                client,
                period="custom",
                start="2026-01-05",
                end="2026-01-05",
                search="  STRASSE  ",
                order="asc",
            ) == [b, c, d]
            assert await history(client, search="strasse", currency="USD") == [d]
            assert await history(client, search="not found") == []

    asyncio.run(exercise())


def test_invalid_income_requests_do_not_write(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with client_for(tmp_path) as client:
            for invalid in (
                {"source": " "},
                {"source": "a" * 101},
                {"description": "a" * 501},
                {"amount": "0"},
                {"amount": "1.001"},
                {"amount": "Infinity"},
                {"amount": 12},
                {"amount": "1000000001"},
                {"currency": "JPY"},
                {"income_date": "2026-01-05T00:00:00"},
                {"income_date": 1767553200},
                {"income_date": "2026-02-30"},
            ):
                response = await client.post("/api/incomes", json=data(**invalid))
                assert response.status_code == 422, response.text
            for params in (
                {"period": "custom"},
                {"period": "custom", "start": "2026-01-05", "end": "2026-01-04"},
                {"period": "this_week", "start": "2026-01-05"},
                {
                    "period": "custom",
                    "start": "2026-01-05T00:00:00Z",
                    "end": "2026-01-05",
                },
                {"period": "yesterday"},
                {"currency": "JPY"},
                {"order": "none"},
            ):
                response = await client.get("/api/incomes", params=params)
                assert response.status_code == 422, response.text

        async with client_for(tmp_path) as client:
            assert await history(client, period="all_time") == []

    asyncio.run(exercise())
