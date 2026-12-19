import asyncio
from base64 import urlsafe_b64encode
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
    app = create_app(tmp_path / "history.db")
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://example.test"
        ) as client:
            yield client


async def add_expense(
    client: AsyncClient,
    expense_date: str,
    name: str = "Lunch",
    description: str = "",
    amount: str = "1",
    category: str = "dining",
    currency: str = "INR",
) -> int:
    response = await client.post(
        "/api/expenses",
        json={
            "name": name,
            "description": description,
            "amount": amount,
            "currency": currency,
            "category": category,
            "expense_date": expense_date,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def seed(client: AsyncClient) -> list[int]:
    return [
        await add_expense(client, "2026-01-04", name="Sunday"),
        await add_expense(client, "2026-01-05", name="Straße"),
        await add_expense(client, "2026-01-05", description="STRASSE", amount="2"),
        await add_expense(
            client, "2026-01-05T23:59:59+05:30", description="Straße", category="other"
        ),
        await add_expense(
            client, "2026-01-06", description="Straße", amount="2", currency="USD"
        ),
        await add_expense(client, "2026-01-07", description="Strasse", amount="3"),
        await add_expense(client, "2026-01-08", name="Tomorrow"),
        await add_expense(client, "2026-01-07", name="100%_"),
    ]


async def history(client: AsyncClient, **params: str | int) -> dict:
    response = await client.get("/api/expenses/history", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def ids(page: dict) -> list[int]:
    return [expense["id"] for expense in page["expenses"]]


def test_periods_and_shared_search_filters(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with client_for(tmp_path) as client:
            a, b, c, d, e, f, g, h = await seed(client)
            default = await history(client)
            assert ids(default) == [h, f, e, d, c, b]
            assert default["total_count"] == 6
            assert default["next_cursor"] is None
            assert ids(await history(client, period="last_week")) == [a]
            assert ids(await history(client, period="this_month")) == [
                h,
                f,
                e,
                d,
                c,
                b,
                a,
            ]
            assert ids(await history(client, period="all_time")) == [
                g,
                h,
                f,
                e,
                d,
                c,
                b,
                a,
            ]

            filtered = await history(
                client,
                period="custom",
                start="2026-01-05",
                end="2026-01-05",
                search="  strasse  ",
                category="dining",
                currency="INR",
                min_amount="1",
                max_amount="2",
            )
            assert ids(filtered) == [c, b]
            assert filtered["total_count"] == 2
            assert ids(await history(client, search="strasse", currency="USD")) == [e]
            assert ids(await history(client, search="strasse", max_amount="1")) == [
                d,
                b,
            ]
            assert ids(await history(client, search="%_")) == [h]
            assert await history(client, search="unmatched") == {
                "expenses": [],
                "total_count": 0,
                "next_cursor": None,
            }

            legacy = await client.get("/api/expenses", params={"name": "strasse"})
            assert legacy.status_code == 200
            assert ids(legacy.json()) == [b]
            unfiltered = await client.get("/api/expenses")
            assert unfiltered.status_code == 200
            assert len(ids(unfiltered.json())) == 8
            assert "by_currency" in unfiltered.json()
            detail = await client.get(f"/api/expenses/{c}")
            assert detail.status_code == 200
            assert detail.json()["id"] == c

    asyncio.run(exercise())


@pytest.mark.parametrize("order", ["asc", "desc"])
def test_cursor_pagination_across_tied_dates(tmp_path: Path, order: str) -> None:
    async def exercise() -> None:
        async with client_for(tmp_path) as client:
            _, b, c, d, _, f, _, h = await seed(client)
            expected = [b, c, d, f, h]
            if order == "desc":
                expected.reverse()
            first = await history(client, currency="INR", limit=1, order=order)
            assert first["total_count"] == 5
            assert len(ids(first)) == 1
            assert first["next_cursor"]
            second = await history(
                client,
                currency="INR",
                limit=2,
                order=order,
                cursor=first["next_cursor"],
            )
            assert second["total_count"] == 5
            assert len(ids(second)) == 2
            assert second["next_cursor"]
            last = await history(
                client,
                currency="INR",
                limit=2,
                order=order,
                cursor=second["next_cursor"],
            )
            assert last["total_count"] == 5
            assert last["next_cursor"] is None
            assert ids(first) + ids(second) + ids(last) == expected

    asyncio.run(exercise())


def test_limits_default_and_invalid_requests(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with client_for(tmp_path) as client:
            for _ in range(101):
                await add_expense(client, "2026-01-05")
            default = await history(client)
            assert len(ids(default)) == 50
            assert default["total_count"] == 101
            maximum = await history(client, limit=100)
            assert len(ids(maximum)) == 100
            assert maximum["total_count"] == 101
            final = await history(client, cursor=maximum["next_cursor"])
            assert len(ids(final)) == 1
            assert final["total_count"] == 101
            assert final["next_cursor"] is None

            for params in [
                {"limit": 0},
                {"limit": 101},
                {"limit": "1.5"},
                {"order": "sideways"},
                {"cursor": ""},
                {"cursor": "not base64!"},
                {"cursor": "x" * 257},
                {"cursor": urlsafe_b64encode(b"not json").decode()},
                {
                    "cursor": urlsafe_b64encode(
                        b'{"expense_date":"invalid","id":1}'
                    ).decode()
                },
                {
                    "cursor": urlsafe_b64encode(
                        b'{"expense_date":"2026-01-05T01:00:00.000000Z","id":0}'
                    ).decode()
                },
                {
                    "cursor": urlsafe_b64encode(
                        b'{"expense_date":"2026-01-05T01:00:00.000000Z","id":9223372036854775808}'
                    ).decode()
                },
                {"period": "custom", "start": "2026-01-05"},
                {"period": "all_time", "end": "2026-01-07"},
                {"min_amount": "3", "max_amount": "2"},
            ]:
                response = await client.get("/api/expenses/history", params=params)
                assert response.status_code == 422, (params, response.text)

    asyncio.run(exercise())


def test_dashboard_count_matches_all_filtered_history_pages(tmp_path: Path) -> None:
    async def exercise() -> None:
        async with client_for(tmp_path) as client:
            _, b, c, d, e, f, _, _ = await seed(client)
            filters = {
                "period": "custom",
                "start": "2026-01-05",
                "end": "2026-01-07",
                "search": "strasse",
                "min_amount": "1",
                "max_amount": "3",
            }
            dashboard = await client.get("/api/expenses/dashboard", params=filters)
            assert dashboard.status_code == 200, dashboard.text
            groups = dashboard.json()["by_currency"]
            assert groups["INR"]["count"] == 4
            assert groups["USD"]["count"] == 1
            total = sum(group["count"] for group in groups.values())
            first = await history(client, **filters, limit=2)
            assert first["total_count"] == total
            second = await history(
                client, **filters, limit=2, cursor=first["next_cursor"]
            )
            assert second["total_count"] == total
            last = await history(
                client, **filters, limit=2, cursor=second["next_cursor"]
            )
            assert last["total_count"] == total
            assert ids(first) + ids(second) + ids(last) == [f, e, d, c, b]
            assert last["next_cursor"] is None

    asyncio.run(exercise())
