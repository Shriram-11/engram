from collections import deque
from datetime import date

import httpx
import pytest

from engram.domain_model.dtos.capture import Extraction, ProposedExpense
from engram.domain_model.dtos.conversation import Filters, Route, TargetArgs
from engram.domain_model.dtos.expense import ExpenseInput
from engram.domain_model.errors import ConfirmationError
from engram.services.capture import CaptureService
from engram.services.conversation import ConversationService
from engram.services.expenses import ExpenseService
from engram.services.ollama import OllamaClient
from engram.storage.database import Database
from engram.storage.sqlite import migrate


@pytest.fixture
def anyio_backend():
    return "asyncio"


def expense_row(**values: str | None) -> ProposedExpense:
    fields = dict.fromkeys(ProposedExpense.model_fields)
    fields.update(values)
    return ProposedExpense(**fields)


class ScriptedModel:
    def __init__(self, *rows: ProposedExpense, operation: str = "create") -> None:
        self.rows = deque(rows)
        self.operation = operation
        self.calls = []

    async def generate(self, prompt: str, schema: type) -> object:
        self.calls.append((prompt, schema))
        if schema is Route:
            return Route(operation=self.operation)
        if schema is Extraction:
            return Extraction(records=[self.rows.popleft()], clarification=None)
        if schema is Filters:
            return Filters(start=date(2020, 1, 1), end=date(2020, 1, 1))
        raise AssertionError(schema)


class QueryModel:
    def __init__(self, responses: dict[type, list]) -> None:
        self.responses = {schema: deque(values) for schema, values in responses.items()}

    async def generate(self, prompt: str, schema: type) -> object:
        return self.responses[schema].popleft()


def make_service(path, model: ScriptedModel) -> tuple[ConversationService, Database]:
    def clock() -> date:
        return date(2026, 12, 18)

    migrate(path)
    database = Database(path)
    return ConversationService(
        ExpenseService(database), CaptureService(model, clock), model, clock
    ), database


@pytest.mark.anyio
async def test_short_cab_expense_has_no_implicit_note(tmp_path):
    model = ScriptedModel(
        expense_row(
            name="cab",
            amount="450",
            category="transport",
            description="450 for cab yesterday",
            date_expression="yesterday",
        )
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        preview = await service.converse("450 for cab yesterday")
        assert preview["status"] == "confirmation"
        row = preview["arguments"]["records"][0]
        assert row["name"] == "cab"
        assert row["amount"] == "450"
        assert row["expense_date"] == "2026-12-17"
        assert row["description"] == ""
        assert (await service.expenses.history()).expenses == []
        saved = await service.confirm(preview["token"])
        assert saved["data"][0]["amount_minor"] == 45000
        assert len((await service.expenses.history()).expenses) == 1
    finally:
        await database.close()


@pytest.mark.anyio
async def test_cab_clarification_correction_and_single_confirmation(tmp_path):
    model = ScriptedModel(
        expense_row(name="cab", category="transport", date_expression="yesterday")
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        first = await service.converse("Paid for the cab yesterday")
        assert first["status"] == "clarification" and first["tool"] == "create"
        assert any(word in first["message"].lower() for word in ("amount", "how much"))
        second = await service.converse("₹450", first["conversation_id"])
        assert second["status"] == "confirmation"
        third = await service.converse(
            "Actually, it was ₹480", first["conversation_id"]
        )
        assert third["status"] == "confirmation"
        row = third["arguments"]["records"][0]
        assert row["name"] == "cab" and row["amount"] == "480"
        assert row["expense_date"] == "2026-12-17" and row["description"] == ""
        with pytest.raises(ConfirmationError):
            await service.confirm(second["token"])
        assert (await service.expenses.history()).expenses == []
        await service.confirm(third["token"])
        with pytest.raises(ConfirmationError):
            await service.confirm(third["token"])
        rows = (await service.expenses.history()).expenses
        assert len(rows) == 1 and rows[0].amount_minor == 48000
        assert rows[0].description == ""
    finally:
        await database.close()


@pytest.mark.anyio
@pytest.mark.parametrize("amount", ["75", "₹75"])
@pytest.mark.parametrize("missing", [None, "null"])
async def test_missing_title_can_be_supplied_as_short_reply(tmp_path, amount, missing):
    model = ScriptedModel(
        expense_row(
            name=missing, category=missing, amount=amount, date_expression="yesterday"
        ),
        expense_row(
            name="Coffee", amount="75", category="dining", date_expression="yesterday"
        ),
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        first = await service.converse("Paid ₹75 yesterday")
        assert first["status"] == "clarification"
        assert any(word in first["message"].lower() for word in ("name", "expense for"))
        second = await service.converse("Coffee", first["conversation_id"])
        assert second["status"] == "confirmation"
        row = second["arguments"]["records"][0]
        assert row["name"].casefold() == "coffee" and row["amount"] == "75"
        assert row["expense_date"] == "2026-12-17" and row["description"] == ""
        assert (await service.expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
async def test_alternative_amounts_never_create_a_preview(tmp_path):
    model = ScriptedModel(
        expense_row(
            name="transport", amount="50", category="transport", date_expression="today"
        )
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        result = await service.converse(
            "I spent either 50 or 100 rupees on transport today"
        )
        assert result["status"] == "clarification"
        assert "token" not in result
        assert (await service.expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
@pytest.mark.parametrize("marker", ["Note: airport pickup", "Note airport pickup"])
async def test_explicit_note_survives_correction_and_new_request_replaces_draft(
    tmp_path,
    marker,
):
    model = ScriptedModel(
        expense_row(
            name="cab",
            amount="450",
            currency="INR",
            category="transport",
            description="airport pickup",
            date_expression="yesterday",
        ),
        expense_row(
            name="tea",
            amount="30",
            currency="INR",
            category="dining",
            date_expression="today",
        ),
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        first = await service.converse(f"450 INR for cab yesterday. {marker}")
        assert first["arguments"]["records"][0]["description"] == "airport pickup"
        corrected = await service.converse(
            "Actually, it was ₹480", first["conversation_id"]
        )
        assert corrected["arguments"]["records"][0]["description"] == "airport pickup"
        new = await service.converse(
            "Add 30 INR for tea today", first["conversation_id"]
        )
        assert new["status"] == "confirmation"
        assert new["arguments"]["records"][0]["name"] == "tea"
        assert new["arguments"]["records"][0]["description"] == ""
        for token in (first["token"], corrected["token"]):
            with pytest.raises(ConfirmationError):
                await service.confirm(token)
        assert (await service.expenses.history()).expenses == []
        assert (await service.confirm(new["token"], cancel=True))[
            "status"
        ] == "cancelled"
        with pytest.raises(ConfirmationError):
            await service.confirm(new["token"])
        assert (await service.expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
async def test_sessions_do_not_share_drafts_or_revoke_each_others_tokens(tmp_path):
    model = ScriptedModel(
        expense_row(
            name="cab", amount="450", category="transport", date_expression="yesterday"
        ),
        expense_row(
            name="tea", amount="30", category="dining", date_expression="today"
        ),
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        first = await service.converse("450 for cab yesterday")
        other = await service.converse("30 for tea today")
        assert first["conversation_id"] != other["conversation_id"]
        corrected = await service.converse(
            "Actually, it was ₹480", first["conversation_id"]
        )
        assert corrected["arguments"]["records"][0]["name"] == "cab"
        with pytest.raises(ConfirmationError):
            await service.confirm(first["token"])
        await service.confirm(other["token"], cancel=True)
        await service.confirm(corrected["token"], cancel=True)
        assert (await service.expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
async def test_expired_confirmation_never_writes(tmp_path):
    model = ScriptedModel(
        expense_row(
            name="cab", amount="450", category="transport", date_expression="yesterday"
        )
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        preview = await service.converse("450 for cab yesterday")
        _, operation, payload = service.pending[preview["token"]]
        service.pending[preview["token"]] = (0, operation, payload)
        with pytest.raises(ConfirmationError):
            await service.confirm(preview["token"])
        assert (await service.expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
async def test_dated_read_refinement_excludes_other_dates_and_currencies(tmp_path):
    model = ScriptedModel(operation="list")
    service, database = make_service(tmp_path / "db", model)
    try:
        for name, day, currency in [
            ("bus", "2026-12-15", "INR"),
            ("cab", "2026-12-16", "USD"),
            ("tea", "2026-12-18", "INR"),
        ]:
            await service.expenses.create(
                ExpenseInput(
                    name=name,
                    amount="10",
                    currency=currency,
                    category="other",
                    expense_date=day,
                )
            )
        first = await service.converse("List expenses on 15 December 2026")
        second = await service.converse(
            "What about 16 December 2026?", first["conversation_id"]
        )
        assert first["status"] == second["status"] == "completed"
        for result, day, name, currency in [
            (first, "2026-12-15", "bus", "INR"),
            (second, "2026-12-16", "cab", "USD"),
        ]:
            assert result["arguments"]["start"] == result["arguments"]["end"] == day
            assert [row["name"] for row in result["data"]["expenses"]] == [name]
            assert set(result["data"]["by_currency"]) == {currency}
        assert len((await service.expenses.history()).expenses) == 3
    finally:
        await database.close()


@pytest.mark.anyio
async def test_no_id_requests_do_not_continue_another_draft(tmp_path):
    model = ScriptedModel(
        expense_row(name="cab", category="transport", date_expression="yesterday"),
        expense_row(amount="450", currency="INR"),
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        first = await service.converse("Paid for the cab yesterday")
        second = await service.converse("₹450")
        assert first["conversation_id"] != second["conversation_id"]
        assert first["status"] == second["status"] == "clarification"
        assert (await service.expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
async def test_expired_session_cannot_revive_draft_or_confirmation(tmp_path):
    model = ScriptedModel(
        expense_row(
            name="cab", amount="450", category="transport", date_expression="yesterday"
        ),
        expense_row(amount="480", currency="INR"),
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        preview = await service.converse("450 for cab yesterday")
        service.conversations[preview["conversation_id"]].expires = 0
        renewed = await service.converse("₹480", preview["conversation_id"])
        assert renewed["conversation_id"] != preview["conversation_id"]
        assert renewed["status"] == "clarification"
        with pytest.raises(ConfirmationError):
            await service.confirm(preview["token"])
        assert (await service.expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
async def test_confirmation_rejects_expired_owner_without_a_new_turn(tmp_path):
    model = ScriptedModel(
        expense_row(
            name="cab", amount="450", category="transport", date_expression="yesterday"
        )
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        preview = await service.converse("450 for cab yesterday")
        service.conversations[preview["conversation_id"]].expires = 0
        with pytest.raises(ConfirmationError):
            await service.confirm(preview["token"])
        assert (await service.expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
async def test_http_cab_correction_and_confirmation_lifecycle(tmp_path, monkeypatch):
    from engram.main import create_app

    model = ScriptedModel(
        expense_row(name="cab", category="transport", date_expression="yesterday")
    )

    async def generate(self, prompt, schema):
        return await model.generate(prompt, schema)

    monkeypatch.setattr(OllamaClient, "generate", generate)
    app = create_app(tmp_path / "db")
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = (
                await client.post(
                    "/api/conversation", json={"text": "Paid for the cab yesterday"}
                )
            ).json()
            second = (
                await client.post(
                    "/api/conversation",
                    json={"text": "₹450", "conversation_id": first["conversation_id"]},
                )
            ).json()
            third = (
                await client.post(
                    "/api/conversation",
                    json={
                        "text": "Actually, it was ₹480",
                        "conversation_id": first["conversation_id"],
                    },
                )
            ).json()
            assert [first["status"], second["status"], third["status"]] == [
                "clarification",
                "confirmation",
                "confirmation",
            ]
            assert (await client.get("/api/expenses")).json()["expenses"] == []
            stale = await client.post(
                "/api/conversation/confirm", json={"token": second["token"]}
            )
            assert stale.status_code == 409
            saved = await client.post(
                "/api/conversation/confirm", json={"token": third["token"]}
            )
            assert saved.status_code == 200
            assert (
                await client.post(
                    "/api/conversation/confirm", json={"token": third["token"]}
                )
            ).status_code == 409
            rows = (await client.get("/api/expenses")).json()["expenses"]
            assert (
                len(rows) == 1
                and rows[0]["amount_minor"] == 48000
                and rows[0]["description"] == ""
            )


@pytest.mark.anyio
async def test_dated_read_category_refinement_and_reset(tmp_path):
    model = QueryModel(
        {
            Route: [Route(operation="list") for _ in range(3)],
            Filters: [Filters(), Filters(category="transport"), Filters()],
        }
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        for name, day, category in [
            ("cab", "2026-12-15", "transport"),
            ("coffee", "2026-12-15", "dining"),
            ("bus", "2026-12-16", "transport"),
        ]:
            await service.expenses.create(
                ExpenseInput(
                    name=name, amount="10", category=category, expense_date=day
                )
            )
        first = await service.converse("List expenses on 15 December 2026")
        refined = await service.converse("Just transport", first["conversation_id"])
        assert refined["status"] == "completed"
        assert (
            refined["arguments"]["start"] == refined["arguments"]["end"] == "2026-12-15"
        )
        assert [row["name"] for row in refined["data"]["expenses"]] == ["cab"]
        reset = await service.converse("Show all expenses", first["conversation_id"])
        assert reset["status"] == "completed"
        assert "start" not in reset["arguments"] and "end" not in reset["arguments"]
        assert len(reset["data"]["expenses"]) == 3
        assert len((await service.expenses.history()).expenses) == 3
    finally:
        await database.close()


@pytest.mark.anyio
async def test_total_date_refinement_preserves_currency(tmp_path):
    model = QueryModel(
        {
            Route: [Route(operation="total"), Route(operation="total")],
            Filters: [Filters(currency="INR"), Filters()],
        }
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        for name, day, currency in [
            ("cab", "2026-12-17", "INR"),
            ("bus", "2026-12-17", "USD"),
            ("tea", "2026-12-18", "INR"),
        ]:
            await service.expenses.create(
                ExpenseInput(
                    name=name,
                    amount="10",
                    currency=currency,
                    category="other",
                    expense_date=day,
                )
            )
        first = await service.converse("How much did I spend in INR?")
        refined = await service.converse(
            "What about yesterday?", first["conversation_id"]
        )
        assert refined["status"] == "completed" and refined["tool"] == "total"
        assert refined["arguments"]["currency"] == "INR"
        assert (
            refined["arguments"]["start"] == refined["arguments"]["end"] == "2026-12-17"
        )
        assert set(refined["data"]) == {"INR"}
        assert refined["data"]["INR"]["total_minor"] == 1000
        assert len((await service.expenses.history()).expenses) == 3
    finally:
        await database.close()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("reply", "amount"),
    [
        ("It was 120 INR", "120"),
        ("₹1,200", "1200"),
        ("Actually, it was ₹1,200.", "1200"),
    ],
)
async def test_amount_reply_accepts_currency_grouping_and_punctuation(
    tmp_path, reply, amount
):
    model = ScriptedModel(
        expense_row(name="lunch", category="dining", date_expression="yesterday")
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        first = await service.converse("Paid for lunch yesterday")
        assert first["status"] == "clarification"
        preview = await service.converse(reply, first["conversation_id"])
        assert preview["status"] == "confirmation"
        assert preview["arguments"]["records"][0]["amount"] == amount
        assert (await service.expenses.history()).expenses == []
        saved = await service.confirm(preview["token"])
        assert saved["data"][0]["amount_minor"] == int(amount) * 100
    finally:
        await database.close()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("Paid for lunch ₹50.", "50"),
        ("₹500 for 2 lunch meals", "500"),
        ("Paid ₹1,200 for lunch", "1200"),
    ],
)
async def test_full_expense_preserves_amount_with_quantity_or_punctuation(
    tmp_path, text, amount
):
    model = ScriptedModel(expense_row(name="lunch", amount=amount, category="dining"))
    service, database = make_service(tmp_path / "db", model)
    try:
        preview = await service.converse(text)
        assert preview["status"] == "confirmation"
        assert preview["arguments"]["records"][0]["amount"] == amount
        assert (await service.expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("text", "operation", "status"),
    [
        ("List expenses today", "list", "completed"),
        ("Delete expense 1", "delete", "confirmation"),
        ("Write me a poem", "unsupported", "clarification"),
    ],
)
async def test_unrelated_request_does_not_become_pending_expense_name(
    tmp_path, text, operation, status
):
    model = QueryModel(
        {
            Route: [Route(operation="create"), Route(operation=operation)],
            Extraction: [
                Extraction(
                    records=[
                        expense_row(
                            amount="75", category="dining", date_expression="yesterday"
                        )
                    ],
                    clarification=None,
                )
            ],
            Filters: [Filters()],
            TargetArgs: [TargetArgs(identifier=1)],
        }
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        await service.expenses.create(
            ExpenseInput(
                name="bus", amount="10", category="transport", expense_date="2026-12-18"
            )
        )
        first = await service.converse("Paid ₹75 yesterday")
        assert first["status"] == "clarification" and "expense for" in first["message"]
        result = await service.converse(text, first["conversation_id"])
        assert result["status"] == status and result["tool"] == operation
        rows = (await service.expenses.history()).expenses
        assert len(rows) == 1 and rows[0].name == "bus"
        if operation == "delete":
            await service.confirm(result["token"], cancel=True)
    finally:
        await database.close()
