from datetime import date

import pytest

from engram.domain_model.dtos.capture import Extraction, ProposedExpense
from engram.domain_model.expense_values import Category
from engram.services.capture import CaptureService


class Fake:
    def __init__(self, rows, clarification=None):
        self.value = Extraction(records=rows, clarification=clarification)

    async def generate(self, prompt, schema):
        self.prompt = prompt
        return self.value


def row(**changes):
    values = dict(
        name="groceries",
        amount="250",
        category="groceries",
        currency=None,
        description=None,
        date_expression="yesterday",
    )
    return ProposedExpense(**(values | changes))


@pytest.mark.anyio
async def test_preview_defaults_and_fixed_clock():
    result = await CaptureService(
        Fake([row(), row(name="bus", category="transport")]), lambda: date(2026, 12, 18)
    ).preview("expenses yesterday")
    assert result.status == "ready"
    assert len(result.records) == 2
    assert result.records[0].expense_date == date(2026, 12, 17)
    assert result.records[0].currency == "INR"


@pytest.mark.anyio
async def test_preview_includes_investment_in_prompt_and_accepts_expense():
    generator = Fake([row(name="mutual fund", category="investment")])
    result = await CaptureService(generator, lambda: date(2026, 12, 18)).preview(
        "invested 250 in mutual fund yesterday"
    )
    assert f"Categories: {', '.join(Category)}." in generator.prompt
    assert result.status == "ready"
    assert result.records[0].category == Category.investment


@pytest.mark.anyio
async def test_preview_clarifies_incomplete_or_ambiguous():
    for proposed in [
        row(amount=None),
        row(date_expression="last Friday"),
        row(currency="XYZ"),
    ]:
        result = await CaptureService(
            Fake([row(), proposed]), lambda: date(2026, 12, 18)
        ).preview("expenses XYZ")
        assert result.status == "clarification"
        assert not result.records


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_capture_routes_preview_and_atomic_validation(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from engram.main import create_app
    from engram.services.ollama import OllamaClient

    async def generate(self, prompt, schema):
        return Extraction(records=[row()], clarification=None)

    monkeypatch.setattr(OllamaClient, "generate", generate)
    with TestClient(create_app(tmp_path / "db")) as client:
        preview = client.post(
            "/api/capture/preview", json={"text": "spent 250 yesterday"}
        )
        assert preview.status_code == 200
        assert client.get("/api/expenses").json()["expenses"] == []
        record = preview.json()["records"][0]
        invalid = dict(record, amount="bad")
        assert (
            client.post(
                "/api/capture/save", json={"records": [record, invalid]}
            ).status_code
            == 422
        )
        assert client.get("/api/expenses").json()["expenses"] == []
        saved = client.post("/api/capture/save", json={"records": [record, record]})
        assert saved.status_code == 201
        assert len(client.get("/api/expenses").json()["expenses"]) == 2


def test_failed_batch_rolls_back(tmp_path):
    import asyncio

    from engram.domain_model.dtos.expense import ExpenseInput
    from engram.domain_model.repositories.expense import ExpenseRepository
    from engram.services.expenses import ExpenseService
    from engram.storage.database import Database
    from engram.storage.sqlite import migrate

    class FailingRepository(ExpenseRepository):
        async def create(self, data):
            if data.name == "fail":
                raise RuntimeError("failure")
            return await super().create(data)

    async def run():
        path = tmp_path / "db"
        migrate(path)
        database = Database(path)
        service = ExpenseService(database, FailingRepository)
        data = dict(amount="1", category="other", expense_date="2026-01-01")
        with pytest.raises(RuntimeError):
            await service.create_many(
                [ExpenseInput(name="ok", **data), ExpenseInput(name="fail", **data)]
            )
        assert (await service.history()).expenses == []
        await database.close()

    asyncio.run(run())


@pytest.mark.anyio
async def test_ollama_malformed_and_unavailable(monkeypatch):
    import httpx

    from engram.domain_model.errors import ModelOutputError, ModelUnavailableError
    from engram.services.ollama import OllamaClient

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, *args, **kwargs):
            return httpx.Response(
                200,
                json={"response": "not json"},
                request=httpx.Request("POST", "http://localhost"),
            )

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    with pytest.raises(ModelOutputError):
        await OllamaClient().generate("test", Extraction)

    async def fail(self, *args, **kwargs):
        raise httpx.ConnectError("unavailable")

    monkeypatch.setattr(FakeClient, "post", fail)
    with pytest.raises(ModelUnavailableError):
        await OllamaClient().generate("test", Extraction)


@pytest.mark.anyio
async def test_english_dates_and_ambiguous_dates():
    for text, expression, expected in [
        (
            "100 rupees on 15th december 2026 for medicine",
            "15th december 2026",
            "2026-12-15",
        ),
        ("12.50 USD for lunch December 15, 2026", "December 15, 2026", "2026-12-15"),
        ("100 rupees on 15th December", "15th December", "2026-12-15"),
        ("100 rupees on December 15", "December 15", "2026-12-15"),
        ("100 rupees on 15/12", None, "2026-12-15"),
        ("1000 rupees for groceries", "today", "2026-12-18"),
        ("100 rupees on 15 Dec 2026", None, "2026-12-15"),
        ("100 rupees on 15/12/2026", None, "2026-12-15"),
        ("100 rupees on 15th of December 2026", None, "2026-12-15"),
    ]:
        result = await CaptureService(
            Fake([row(date_expression=expression)]), lambda: date(2026, 12, 18)
        ).preview(text)
        assert result.status == "ready", (text, result)
        assert result.records[0].expense_date.isoformat() == expected
    for text, expression in [
        ("100 on 05/06/2026", None),
        ("100 on 31 February 2026", "31 February 2026"),
        ("100 on 05/06", None),
        ("100 on tomorrow", "tomorrow"),
        ("100 on 26 December", "26 December"),
        ("100 on 2027-01-01", "2027-01-01"),
    ]:
        result = await CaptureService(
            Fake([row(date_expression=expression)]), lambda: date(2026, 12, 18)
        ).preview(text)
        assert result.status == "clarification"


@pytest.mark.anyio
async def test_batch_undated_record_requires_clarification():
    result = await CaptureService(
        Fake([row(date_expression=None), row(name="bus", date_expression=None)]),
        lambda: date(2026, 12, 18),
    ).preview("groceries and bus on 15 December 2026")
    assert result.status == "clarification"
    assert result.records == []
