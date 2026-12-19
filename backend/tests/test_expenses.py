import asyncio
import sqlite3

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from engram.domain_model.dtos.expense import (
    ExpenseHistory,
    ExpenseInput,
    ExpenseOutput,
    ExpenseStats,
    MonthlyExpenseStats,
)
from engram.domain_model.models.expense import Expense
from engram.domain_model.repositories.expense import ExpenseRepository
from engram.main import create_app
from engram.services.expenses import ExpenseService
from engram.storage import sqlite
from engram.storage.database import Database
from engram.storage.sqlite import migrate


def expense(
    amount="12.34",
    category="groceries",
    date="2026-01-01",
    currency="INR",
    name="Lunch",
):
    return {
        "name": name,
        "amount": amount,
        "category": category,
        "currency": currency,
        "description": "note",
        "expense_date": date,
    }


def test_persistence_validation_and_crud(tmp_path):
    path = tmp_path / "db"
    with TestClient(create_app(path)) as client:
        saved = client.post("/api/expenses", json=expense()).json()
        assert saved["amount_minor"] == 1234
        assert client.post("/api/expenses", json=expense("1.234")).status_code == 422
        assert (
            client.post("/api/expenses", json=expense(category="invalid")).status_code
            == 422
        )
        assert (
            client.post("/api/expenses", json=expense(currency="XYZ")).status_code
            == 422
        )
        assert (
            client.post(
                "/api/expenses", json=expense(date="2026-01-01T12:00:00")
            ).status_code
            == 422
        )
        assert client.post("/api/expenses", json=expense(date=0)).status_code == 422
        assert (
            client.post("/api/expenses", json=expense(date="0001-01-01")).status_code
            == 422
        )
        assert (
            client.get("/api/expenses", params={"start": "0001-01-01"}).status_code
            == 422
        )
    with TestClient(create_app(path)) as client:
        assert client.get(f"/api/expenses/{saved['id']}").json() == saved
        assert (
            client.put(f"/api/expenses/{saved['id']}", json=expense("0")).status_code
            == 422
        )
        assert client.get(f"/api/expenses/{saved['id']}").json() == saved
        assert (
            client.put(f"/api/expenses/{saved['id']}", json=expense("2.00")).json()[
                "amount_minor"
            ]
            == 200
        )
        assert client.put("/api/expenses/999", json=expense()).status_code == 404
        assert client.delete(f"/api/expenses/{saved['id']}").status_code == 204
        assert client.delete(f"/api/expenses/{saved['id']}").status_code == 404


def test_filters_and_local_dates(tmp_path):
    with TestClient(create_app(tmp_path / "db")) as client:
        a = client.post(
            "/api/expenses",
            json=expense("1.00", date="2025-12-31T18:30:00Z", name="Straße"),
        ).json()
        b = client.post(
            "/api/expenses",
            json=expense("2.00", date="2026-01-01T18:29:59Z", name="STRASSE"),
        ).json()
        client.post(
            "/api/expenses",
            json=expense("3.00", date="2026-01-01T18:30:00Z", currency="USD"),
        )
        result = client.get(
            "/api/expenses",
            params={
                "start": "2026-01-01",
                "end": "2026-01-01",
                "name": "strasse",
                "min_amount": "1.00",
                "max_amount": "2.00",
            },
        ).json()
        assert [x["id"] for x in result["expenses"]] == [b["id"], a["id"]]
        assert result["by_currency"]["INR"]["total_minor"] == 300
        assert [
            x["id"]
            for x in client.get(
                "/api/expenses", params={"order": "asc", "currency": "INR"}
            ).json()["expenses"]
        ] == [a["id"], b["id"]]
        assert (
            client.get(
                "/api/expenses", params={"min_amount": "3", "max_amount": "2"}
            ).status_code
            == 422
        )
        assert (
            client.get(
                "/api/expenses", params={"start": "2026-02-01", "end": "2026-01-01"}
            ).status_code
            == 422
        )


def test_stats_currency_gap_and_empty(tmp_path):
    with TestClient(create_app(tmp_path / "db")) as client:
        assert client.get("/api/expenses/stats/overall").json() == {"by_currency": {}}
        for value, month, currency in [
            ("10", "2026-01-05", "INR"),
            ("20", "2026-02-05", "INR"),
            ("30", "2026-04-05", "INR"),
            ("5", "2026-02-05", "USD"),
        ]:
            assert (
                client.post(
                    "/api/expenses", json=expense(value, date=month, currency=currency)
                ).status_code
                == 201
            )
        stats = client.get("/api/expenses/stats/overall").json()["by_currency"]
        assert (
            stats["INR"]["total_minor"] == 6000 and stats["USD"]["total_minor"] == 500
        )
        assert set(stats["INR"]) == {
            "total_minor",
            "count",
            "by_category",
            "by_month",
            "min",
            "max",
            "average_minor",
            "top_category",
            "monthly",
        }
        assert stats["INR"]["min"]["amount_minor"] == 1000
        assert stats["INR"]["max"]["amount_minor"] == 3000
        series = stats["INR"]["monthly"]
        assert (
            series[1]["delta_percent"] == 100
            and series[2]["previous_total_minor"] == 0
            and series[2]["delta_percent"] is None
        )
        feb = client.get("/api/expenses/stats/month/2026-02").json()["by_currency"]
        assert feb["INR"]["delta_minor"] == 1000 and feb["INR"]["average_minor"] == 2000
        march = client.get("/api/expenses/stats/month/2026-03").json()["by_currency"]
        assert march["INR"]["delta_percent"] == -100
        assert march["INR"]["average_minor"] is None
        assert march["INR"]["min"] is None and march["INR"]["max"] is None
        assert march["INR"]["by_category"] == {}
        assert (
            client.get("/api/expenses/stats/month/2026-06").json()["by_currency"] == {}
        )
        assert client.get("/api/expenses/stats/month/bad").status_code == 422


def test_migrate_v1(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE expenses (id INTEGER PRIMARY KEY, amount_minor INTEGER NOT NULL, currency TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL, expense_date TEXT NOT NULL)"
        )
        db.execute(
            'INSERT INTO expenses VALUES (7,100,"INR","Mystery","old note","2026-01-01")'
        )
        db.execute('INSERT INTO expenses VALUES (8,200,"INR","FOOD","","2026-01-02")')
        db.execute("PRAGMA user_version=1")
    with TestClient(create_app(path)) as client:
        row = client.get("/api/expenses/7").json()
        assert (
            row["name"] == "old note"
            and row["description"] == "old note"
            and row["category"] == "other"
            and row["legacy_category"] == "Mystery"
        )
        assert row["expense_date"] == "2025-12-31T18:30:00.000000Z"
        assert client.get("/api/expenses/8").json()["category"] == "dining"
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 4
        assert db.execute("SELECT COUNT(*) FROM incomes").fetchone()[0] == 0


def seed_v3(db: sqlite3.Connection) -> None:
    db.execute(
        """CREATE TABLE expenses (id INTEGER PRIMARY KEY AUTOINCREMENT,
           name TEXT NOT NULL CHECK(length(trim(name)) > 0),
           amount_minor INTEGER NOT NULL CHECK(amount_minor > 0),
           currency TEXT NOT NULL CHECK(currency IN ('INR','USD','EUR','GBP')),
           category TEXT NOT NULL CHECK(category IN ('groceries','dining','transport','housing',
           'utilities','health','shopping','entertainment','travel','education','other')),
           description TEXT NOT NULL, expense_date TEXT NOT NULL, legacy_category TEXT)"""
    )
    db.execute(
        "INSERT INTO expenses VALUES (7, 'bus', 123, 'INR', 'transport', 'note', '2026-01-01T00:00:00.000000Z', 'Transportation')"
    )
    db.execute(
        "INSERT INTO expenses VALUES (10, 'lunch', 1234, 'USD', 'dining', '', '2026-01-02T00:00:00.000000Z', NULL)"
    )
    db.execute("DELETE FROM expenses WHERE id = 10")
    db.execute("PRAGMA user_version = 3")


def test_v4_fresh_schema_is_idempotent_with_existing_income(tmp_path):
    path = tmp_path / "v4.db"
    migrate(path)
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (4,)
        db.execute(
            "INSERT INTO incomes VALUES (5, 'Salary', 10000, 'INR', 'note', '2026-01-01T00:00:00.000000Z')"
        )
        original = db.execute("SELECT * FROM incomes").fetchall()
    migrate(path)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT * FROM incomes").fetchall() == original
        assert db.execute(
            "SELECT seq FROM sqlite_sequence WHERE name = 'incomes'"
        ).fetchone() == (5,)


@pytest.mark.parametrize("empty", [False, True])
def test_migrate_v3_preserves_expenses_and_sequence(tmp_path, empty):
    path = tmp_path / "v3.db"
    with sqlite3.connect(path) as db:
        seed_v3(db)
        if empty:
            db.execute("DELETE FROM expenses")
        original = db.execute("SELECT * FROM expenses").fetchall()
        assert db.execute("SELECT seq FROM sqlite_sequence").fetchone() == (10,)

    migrate(path)
    migrate(path)
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (4,)
        assert db.execute("SELECT * FROM expenses").fetchall() == original
        assert db.execute("SELECT seq FROM sqlite_sequence").fetchone() == (10,)
        assert db.execute("SELECT COUNT(*) FROM incomes").fetchone()[0] == 0

    async def exercise() -> None:
        app = create_app(path)
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client,
        ):
            response = await client.post(
                "/api/expenses", json=expense(category="investment")
            )
            assert response.status_code == 201
            saved = response.json()
            assert saved["id"] == 11
            assert saved["category"] == "investment"
            assert (await client.get("/api/expenses/11")).json() == saved
            response = await client.get(
                "/api/expenses", params={"category": "investment"}
            )
            assert response.json()["expenses"] == [saved]
            response = await client.put(
                "/api/expenses/11", json=expense("25.00", category="investment")
            )
            assert response.status_code == 200
            updated = response.json()
            assert updated["amount_minor"] == 2500
            assert updated["category"] == "investment"
            assert (await client.get("/api/expenses/11")).json() == updated
            assert (await client.delete("/api/expenses/11")).status_code == 204

    asyncio.run(exercise())
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT * FROM expenses").fetchall() == original


def test_migrate_v3_rolls_back_expenses_and_income_schema(tmp_path, monkeypatch):
    path = tmp_path / "v3-rollback.db"
    with sqlite3.connect(path) as db:
        seed_v3(db)
        original_schema = db.execute(
            "SELECT name, sql FROM sqlite_master ORDER BY name"
        ).fetchall()
        original = db.execute("SELECT * FROM expenses").fetchall()

    create_income_schema = sqlite.create_income_schema

    def fail_after_income_creation(db: sqlite3.Connection) -> None:
        create_income_schema(db)
        raise RuntimeError("migration interrupted")

    monkeypatch.setattr(sqlite, "create_income_schema", fail_after_income_creation)
    with pytest.raises(RuntimeError, match="migration interrupted"):
        migrate(path)
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (3,)
        assert (
            db.execute("SELECT name, sql FROM sqlite_master ORDER BY name").fetchall()
            == original_schema
        )
        assert db.execute("SELECT * FROM expenses").fetchall() == original
        assert db.execute("SELECT seq FROM sqlite_sequence").fetchone() == (10,)


def test_service_rolls_back_after_flushed_write(tmp_path, monkeypatch):
    path = tmp_path / "rollback.db"
    migrate(path)
    database = Database(path)
    original_create = ExpenseRepository.create

    async def fail_after_flush(self, values):
        await original_create(self, values)
        raise RuntimeError("simulated failure after flush")

    monkeypatch.setattr(ExpenseRepository, "create", fail_after_flush)

    async def exercise():
        with pytest.raises(RuntimeError, match="simulated failure"):
            await ExpenseService(database).create(ExpenseInput(**expense()))
        await database.close()

    asyncio.run(exercise())
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 0


def test_repository_models_and_service_dtos(tmp_path):
    path = tmp_path / "boundary.db"
    migrate(path)
    database = Database(path)
    service = ExpenseService(database)

    async def exercise():
        created = await service.create(ExpenseInput(**expense()))
        assert isinstance(created, ExpenseOutput)
        async with database.sessions() as session:
            repository = ExpenseRepository(session)
            assert isinstance(await repository.get(created.id), Expense)
            assert all(isinstance(item, Expense) for item in await repository.history())
        assert isinstance(await service.get(created.id), ExpenseOutput)
        assert isinstance(
            await service.update(created.id, ExpenseInput(**expense("2"))),
            ExpenseOutput,
        )
        assert isinstance(await service.history(), ExpenseHistory)
        assert isinstance(await service.stats(), ExpenseStats)
        assert isinstance(await service.stats("2026-01"), MonthlyExpenseStats)
        await database.close()

    asyncio.run(exercise())


def test_expense_error_responses(tmp_path):
    with TestClient(create_app(tmp_path / "errors.db")) as client:
        assert client.get("/api/expenses/123").json() == {"detail": "Expense not found"}
        assert client.delete("/api/expenses/123").json() == {
            "detail": "Expense not found"
        }
        response = client.get("/api/expenses", params={"min_amount": "invalid"})
        assert response.status_code == 422
        assert response.json()["detail"].startswith("Amount must be positive")
        response = client.get("/api/expenses/stats/month/bad")
        assert response.status_code == 422
        assert response.json() == {"detail": "Month must be YYYY-MM"}


def test_service_accepts_repository_factory(tmp_path):
    path = tmp_path / "injection.db"
    migrate(path)
    database = Database(path)
    sessions_seen = []

    def factory(session):
        sessions_seen.append(session)
        return ExpenseRepository(session)

    async def exercise():
        result = await ExpenseService(database, repository_factory=factory).create(
            ExpenseInput(**expense())
        )
        assert result.amount_minor == 1234
        assert len(sessions_seen) == 1
        await database.close()

    asyncio.run(exercise())
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT amount_minor FROM expenses").fetchone() == (1234,)


def test_migration_failure_rolls_back_schema_and_data(tmp_path):
    path = tmp_path / "failed-migration.db"
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE expenses (id INTEGER PRIMARY KEY, amount_minor INTEGER NOT NULL, currency TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL, expense_date TEXT NOT NULL)"
        )
        db.executemany(
            "INSERT INTO expenses VALUES (?, ?, ?, ?, ?, ?)",
            [
                (1, 100, "INR", "food", "first", "2026-01-01"),
                (2, 200, "INR", "food", "second", "invalid-date"),
            ],
        )
        db.execute("PRAGMA user_version=1")
    with pytest.raises(ValueError):
        migrate(path)
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        assert db.execute(
            "SELECT id, description FROM expenses ORDER BY id"
        ).fetchall() == [(1, "first"), (2, "second")]
        assert (
            db.execute(
                "SELECT name FROM sqlite_master WHERE name='expenses_v1'"
            ).fetchone()
            is None
        )
