from datetime import date

import pytest

from engram.domain_model.dtos.conversation import CreateArgs, Decision
from engram.domain_model.errors import ConfirmationError, ToolDispatchError
from engram.services.capture import CaptureService
from engram.services.conversation import ConversationService
from engram.services.expenses import ExpenseService
from engram.services.ollama import OllamaClient
from engram.services.tools import ToolRegistry
from engram.storage.database import Database
from engram.storage.sqlite import migrate


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_dispatch_rejects_before_handler():
    registry = ToolRegistry()
    calls = []

    async def handler(args):
        calls.append(args)

    registry.register("create", CreateArgs, handler)
    with pytest.raises(ToolDispatchError):
        await registry.dispatch("missing", {})
    with pytest.raises(ToolDispatchError):
        await registry.dispatch("create", {"records": []})
    assert calls == []


@pytest.mark.anyio
async def test_confirmation_stale_ambiguity_replay_and_totals(tmp_path):
    path = tmp_path / "db"
    migrate(path)
    database = Database(path)
    expenses = ExpenseService(database)
    model = OllamaClient()
    service = ConversationService(
        expenses, CaptureService(model), model, lambda: date(2026, 12, 18)
    )
    record = {
        "name": "bus",
        "amount": "12.50",
        "currency": "INR",
        "category": "transport",
        "expense_date": "2026-12-01",
    }
    other = dict(record, currency="USD", expense_date="2026-11-01")
    created = await service.registry.dispatch("create", {"records": [record, other]})
    totals = await service.registry.dispatch("total", {})
    assert totals["INR"]["total_minor"] == 1250
    assert totals["USD"]["total_minor"] == 1250
    comparison = await service.registry.dispatch(
        "compare", {"first_month": "2026-11", "second_month": "2026-12"}
    )
    assert comparison["USD"]["delta_minor"] == -1250
    assert comparison["INR"]["delta_minor"] == 1250
    ambiguous = await service.registry.dispatch("delete", {"filters": {"name": "bus"}})
    assert ambiguous["status"] == "clarification"
    assert len((await expenses.history()).expenses) == 2
    preview = await service.registry.dispatch(
        "edit", {"identifier": created[0].id, "patch": {"amount": "20"}}
    )
    assert preview["before"]["amount_minor"] == 1250
    assert (await expenses.get(created[0].id)).amount_minor == 1250
    result = await service.confirm(preview["token"])
    assert result["data"]["amount_minor"] == 2000
    with pytest.raises(ConfirmationError):
        await service.confirm(preview["token"])
    preview = await service.registry.dispatch("delete", {"identifier": created[0].id})
    await expenses.update(created[0].id, CreateArgs(records=[record]).records[0])
    with pytest.raises(ConfirmationError):
        await service.confirm(preview["token"])
    assert await expenses.get(created[0].id)
    preview = await service.registry.dispatch("delete", {"identifier": created[0].id})
    assert (await service.confirm(preview["token"], True))["status"] == "cancelled"
    with pytest.raises(ConfirmationError):
        await service.confirm(preview["token"])
    preview = await service.registry.dispatch("delete", {"identifier": created[0].id})
    _, operation, payload = service.pending[preview["token"]]
    service.pending[preview["token"]] = (0, operation, payload)
    with pytest.raises(ConfirmationError):
        await service.confirm(preview["token"])
    with pytest.raises(ToolDispatchError):
        await service.registry.dispatch("delete", {"filters": {"name": "   "}})
    await database.close()


def test_v2_migration_and_no_id_reuse(tmp_path):
    import sqlite3

    path = tmp_path / "v2.db"
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE expenses (id INTEGER PRIMARY KEY, name TEXT NOT NULL, amount_minor INTEGER NOT NULL, currency TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL, expense_date TEXT NOT NULL, legacy_category TEXT)"
        )
        db.execute(
            "INSERT INTO expenses VALUES (7, 'bus', 100, 'INR', 'transport', '', '2026-01-01T00:00:00Z', NULL)"
        )
        db.execute("PRAGMA user_version=2")
    migrate(path)
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 4
        assert db.execute("SELECT COUNT(*) FROM incomes").fetchone()[0] == 0
        assert db.execute("SELECT id FROM expenses").fetchone()[0] == 7
        db.execute("DELETE FROM expenses WHERE id=7")
        db.execute(
            "INSERT INTO expenses (name,amount_minor,currency,category,description,expense_date) VALUES ('bus',100,'INR','transport','','2026-01-01')"
        )
        assert db.execute("SELECT id FROM expenses").fetchone()[0] > 7


def test_v2_migration_rolls_back_on_invalid_row(tmp_path):
    import sqlite3

    path = tmp_path / "v2.db"
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TABLE expenses (id INTEGER PRIMARY KEY, name TEXT NOT NULL, amount_minor INTEGER NOT NULL, currency TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL, expense_date TEXT NOT NULL, legacy_category TEXT)"
        )
        db.execute(
            "INSERT INTO expenses VALUES (1, 'bus', -1, 'INR', 'transport', '', '2026-01-01', NULL)"
        )
        db.execute("PRAGMA user_version=2")
    with pytest.raises(sqlite3.IntegrityError):
        migrate(path)
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        assert db.execute("SELECT amount_minor FROM expenses").fetchone()[0] == -1


def test_conversation_api_creation_and_replay(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from engram.main import create_app

    async def chat(self, messages, schema):
        assert schema is Decision
        return Decision(
            operation="create",
            arguments={
                "records": [
                    {
                        "name": "lunch",
                        "amount": "20",
                        "currency": "INR",
                        "category": "dining",
                        "description": "",
                        "date_expression": "2026-12-18",
                    }
                ]
            },
        )

    monkeypatch.setattr(OllamaClient, "chat", chat)
    with TestClient(create_app(tmp_path / "db")) as client:
        preview = client.post(
            "/api/conversation", json={"text": "I spent 20 INR on lunch on 2026-12-18"}
        )
        assert preview.status_code == 200
        assert preview.json()["status"] == "confirmation"
        assert client.get("/api/expenses").json()["expenses"] == []
        token = preview.json()["token"]
        saved = client.post("/api/conversation/confirm", json={"token": token})
        assert saved.status_code == 200
        assert saved.json()["data"][0]["amount_minor"] == 2000
        assert (
            client.post("/api/conversation/confirm", json={"token": token}).status_code
            == 409
        )
        assert len(client.get("/api/expenses").json()["expenses"]) == 1


@pytest.mark.anyio
async def test_route_date_and_month_grounding(tmp_path):
    from engram.domain_model.dtos.conversation import CompareArgs, Filters

    class FakeModel:
        def __init__(self):
            self.operation = "list"
            self.arguments = Filters(start=date(2026, 12, 18))

        async def chat(self, messages, schema):
            assert schema is Decision
            return Decision(
                operation=self.operation,
                arguments=self.arguments.model_dump(mode="json", exclude_none=True),
            )

    path = tmp_path / "db"
    migrate(path)
    db = Database(path)
    model = FakeModel()
    service = ConversationService(
        ExpenseService(db), CaptureService(model), model, lambda: date(2026, 12, 18)
    )
    result = await service.converse("List expenses today")
    assert result["arguments"]["start"] == result["arguments"]["end"] == "2026-12-18"
    model.operation = "compare"
    model.arguments = CompareArgs(first_month="2026-12", second_month="2026-11")
    result = await service.converse("Compare November 2026 and December 2026")
    assert result["status"] == "clarification"
    await db.close()


@pytest.mark.anyio
async def test_date_queries_do_not_broaden(tmp_path):
    from engram.domain_model.dtos.conversation import Filters
    from engram.domain_model.dtos.expense import ExpenseInput

    class FakeModel:
        def __init__(self):
            self.filters = Filters(name="invented", category="dining", currency="USD")

        async def chat(self, messages, schema):
            assert schema is Decision
            return Decision(
                operation="list",
                arguments=self.filters.model_dump(mode="json", exclude_none=True),
            )

    path = tmp_path / "db"
    migrate(path)
    db = Database(path)
    expenses = ExpenseService(db)
    for day in ("1999-12-30", "1999-12-31", "2000-01-01", "2026-12-18"):
        await expenses.create(
            ExpenseInput(name=day, amount="1", category="other", expense_date=day)
        )
    model = FakeModel()
    service = ConversationService(
        expenses, CaptureService(model), model, lambda: date(2026, 12, 18)
    )
    assert (await service.converse("List expenses today"))["status"] == "clarification"
    model.filters = Filters()
    for request, expected in [
        ("List expenses today", {"2026-12-18"}),
        ("List expenses on 1999-12-31", {"1999-12-31"}),
        ("List expenses from 1999-12-30 to 1999-12-31", {"1999-12-30", "1999-12-31"}),
    ]:
        result = await service.converse(request)
        assert result["status"] == "completed"
        assert {row["name"] for row in result["data"]["expenses"]} == expected
    for request in (
        "List expenses last Friday",
        "List expenses in 1999",
        "List expenses 05/06/1999",
    ):
        assert (await service.converse(request))["status"] == "clarification"
    await db.close()


@pytest.mark.anyio
async def test_category_query_on_is_not_a_date(tmp_path):
    from engram.domain_model.dtos.conversation import Filters
    from engram.domain_model.dtos.expense import ExpenseInput

    class FakeModel:
        async def chat(self, messages, schema):
            assert schema is Decision
            return Decision(
                operation="total",
                arguments=Filters(category="groceries").model_dump(
                    mode="json", exclude_none=True
                ),
            )

    path = tmp_path / "db"
    migrate(path)
    db = Database(path)
    expenses = ExpenseService(db)
    await expenses.create(
        ExpenseInput(
            name="rice", amount="10", category="groceries", expense_date="1999-12-31"
        )
    )
    model = FakeModel()
    service = ConversationService(expenses, CaptureService(model), model)
    result = await service.converse("How much did I spend on groceries?")
    assert result["data"]["INR"]["total_minor"] == 1000
    await db.close()


@pytest.mark.anyio
async def test_natural_date_read_ranges(tmp_path):
    from engram.domain_model.dtos.conversation import Filters
    from engram.domain_model.dtos.expense import ExpenseInput

    class FakeModel:
        async def chat(self, messages, schema):
            assert schema is Decision
            return Decision(
                operation="list",
                arguments=Filters().model_dump(mode="json", exclude_none=True),
            )

    path = tmp_path / "db"
    migrate(path)
    db = Database(path)
    expenses = ExpenseService(db)
    for day in ("2026-12-14", "2026-12-15", "2026-12-16"):
        await expenses.create(
            ExpenseInput(name=day, amount="1", category="other", expense_date=day)
        )
    model = FakeModel()
    service = ConversationService(
        expenses, CaptureService(model), model, lambda: date(2026, 12, 18)
    )
    result = await service.converse("List expenses on 15th December 2026")
    assert [row["name"] for row in result["data"]["expenses"]] == ["2026-12-15"]
    result = await service.converse(
        "List expenses from December 14, 2026 to 15 Dec 2026"
    )
    assert {row["name"] for row in result["data"]["expenses"]} == {
        "2026-12-14",
        "2026-12-15",
    }
    assert (await service.converse("List expenses from 15 December 2026"))[
        "status"
    ] == "clarification"
    await db.close()


def test_conversation_english_date_preview_no_write(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from engram.main import create_app

    async def chat(self, messages, schema):
        assert schema is Decision
        return Decision(
            operation="create",
            arguments={
                "records": [
                    {
                        "name": "medicine",
                        "amount": "100",
                        "currency": "INR",
                        "category": "health",
                        "description": "",
                    }
                ]
            },
        )

    monkeypatch.setattr(OllamaClient, "chat", chat)
    with TestClient(create_app(tmp_path / "db")) as client:
        response = client.post(
            "/api/conversation",
            json={"text": "100 rupees on 15th december 2026 for medicine"},
        )
        assert (
            response.json()["arguments"]["records"][0]["expense_date"] == "2026-12-15"
        )
        assert client.get("/api/expenses").json()["expenses"] == []


@pytest.mark.anyio
async def test_informal_dated_read_is_scoped_and_read_only(tmp_path):
    from engram.domain_model.dtos.expense import ExpenseInput

    class FakeModel:
        async def chat(self, messages, schema):
            assert schema is Decision
            text = messages[-1]["content"]
            if "write a poem" in text or "and delete" in text:
                return Decision(operation="clarify")
            return Decision(
                operation="total" if text.startswith("How much") else "list"
            )

    path = tmp_path / "db"
    migrate(path)
    db = Database(path)
    expenses = ExpenseService(db)
    for name, day in [("medicine", "2026-12-18"), ("bus", "2026-12-17")]:
        await expenses.create(
            ExpenseInput(name=name, amount="10", category="other", expense_date=day)
        )
    model = FakeModel()
    service = ConversationService(
        expenses, CaptureService(model), model, lambda: date(2026, 12, 18)
    )
    for text in (
        "what did i spent on , on 18th december",
        "What did I spend on 18 December?",
        "What did I buy on 18th December?",
    ):
        result = await service.converse(text)
        assert result["tool"] == "list"
        assert (
            result["arguments"]["start"] == result["arguments"]["end"] == "2026-12-18"
        )
        assert [row["name"] for row in result["data"]["expenses"]] == ["medicine"]
    result = await service.converse("How much did I spend on 18 December?")
    assert result["tool"] == "total"
    assert result["data"]["INR"]["total_minor"] == 1000
    for text in (
        "what did I spend on 18 December and delete expense 1",
        "write a poem about 18 December",
    ):
        assert (await service.converse(text))["status"] == "clarification"
    assert len((await expenses.history()).expenses) == 2
    await db.close()
