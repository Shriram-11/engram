from collections import deque
from datetime import date

import httpx
import pytest

from engram.domain_model.dtos.conversation import Decision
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


class ScriptedChat:
    def __init__(self, *decisions: Decision) -> None:
        self.decisions = deque(decisions)
        self.messages = []

    async def chat(self, messages: list[dict], schema: type[Decision]) -> Decision:
        assert schema is Decision
        self.messages.append(messages)
        return self.decisions.popleft()


def create_decision(
    *, draft_action: str | None = None, **fields: str | None
) -> Decision:
    arguments = {"records": [fields]}
    if draft_action:
        arguments["draft_action"] = draft_action
    return Decision(operation="create", arguments=arguments)


def make_service(path, model: ScriptedChat) -> tuple[ConversationService, Database]:
    migrate(path)
    database = Database(path)

    def clock() -> date:
        return date(2026, 12, 18)

    return (
        ConversationService(
            ExpenseService(database), CaptureService(model, clock), model, clock
        ),
        database,
    )


@pytest.mark.anyio
async def test_clarification_continues_to_confirmed_write(tmp_path):
    model = ScriptedChat(
        create_decision(name="lunch", category="dining", date_expression="today"),
        create_decision(draft_action="update", amount="120", currency="INR"),
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        first = await service.converse("Add an expense for lunch today")
        assert first["status"] == "clarification"
        assert (await service.expenses.history()).expenses == []
        second = await service.converse("It was 120 INR", first["conversation_id"])
        assert second["status"] == "confirmation"
        assert second["arguments"]["records"][0] == {
            "name": "lunch",
            "amount": "120",
            "category": "dining",
            "currency": "INR",
            "description": "",
            "expense_date": "2026-12-18",
        }
        assert "lunch" in str(model.messages[1])
        assert (await service.expenses.history()).expenses == []
        saved = await service.confirm(second["token"])
        assert saved["data"][0]["amount_minor"] == 12000
        assert len((await service.expenses.history()).expenses) == 1
    finally:
        await database.close()


@pytest.mark.anyio
async def test_corrected_preview_invalidates_old_token_and_preserves_note(tmp_path):
    model = ScriptedChat(
        create_decision(
            name="taxi",
            amount="80",
            currency="INR",
            category="transport",
            description="airport pickup",
            date_expression="today",
        ),
        create_decision(draft_action="update", amount="95", currency="INR"),
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        first = await service.converse(
            "Add 80 INR for a taxi today. Note: airport pickup"
        )
        second = await service.converse(
            "Actually make that 95 INR", first["conversation_id"]
        )
        assert second["status"] == "confirmation"
        assert second["arguments"]["records"][0]["description"] == "airport pickup"
        assert (await service.expenses.history()).expenses == []
        with pytest.raises(ConfirmationError):
            await service.confirm(first["token"])
        assert (await service.expenses.history()).expenses == []
        saved = await service.confirm(second["token"])
        assert saved["data"][0]["amount_minor"] == 9500
        assert saved["data"][0]["description"] == "airport pickup"
        with pytest.raises(ConfirmationError):
            await service.confirm(second["token"])
        assert len((await service.expenses.history()).expenses) == 1
    finally:
        await database.close()


@pytest.mark.anyio
async def test_ambiguous_date_can_be_resolved_and_chats_are_isolated(tmp_path):
    model = ScriptedChat(
        create_decision(
            name="medicine",
            amount="70",
            currency="INR",
            category="health",
            date_expression="05/06/2026",
        ),
        create_decision(
            name="coffee",
            amount="45",
            currency="INR",
            category="dining",
            date_expression="today",
        ),
        create_decision(draft_action="update", date_expression="6 May 2026"),
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        first = await service.converse("Add 70 INR for medicine on 05/06/2026")
        assert first["status"] == "clarification"
        other = await service.converse("Record 45 INR for coffee today")
        assert other["conversation_id"] != first["conversation_id"]
        resolved = await service.converse("I mean 6 May 2026", first["conversation_id"])
        assert resolved["status"] == "confirmation"
        assert resolved["arguments"]["records"][0]["name"] == "medicine"
        assert resolved["arguments"]["records"][0]["expense_date"] == "2026-05-06"
        assert "coffee" not in str(model.messages[2])
        assert (await service.expenses.history()).expenses == []
        await service.confirm(other["token"], cancel=True)
        await service.confirm(resolved["token"], cancel=True)
        assert (await service.expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
@pytest.mark.parametrize("description", ["Record 45 INR for coffee today", "coffee"])
async def test_read_preserves_pending_confirmation_and_never_writes(
    tmp_path, description
):
    model = ScriptedChat(
        create_decision(
            name="coffee",
            amount="45",
            category="dining",
            currency="INR",
            date_expression="today",
            description=description,
        ),
        Decision(operation="list", arguments={"currency": "INR"}),
    )
    service, database = make_service(tmp_path / "db", model)
    try:
        preview = await service.converse("Record 45 INR for coffee today")
        assert preview["arguments"]["records"][0]["description"] == ""
        read = await service.converse(
            "List expenses in INR", preview["conversation_id"]
        )
        assert read["status"] == "completed"
        assert read["active_confirmation"]["token"] == preview["token"]
        assert (await service.expenses.history()).expenses == []
        await service.confirm(preview["token"], cancel=True)
        assert (await service.expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
async def test_conversation_http_continuation_and_token_replay(tmp_path, monkeypatch):
    from engram.main import create_app

    model = ScriptedChat(
        create_decision(name="lunch", category="dining"),
        create_decision(draft_action="update", amount="120", currency="INR"),
    )

    async def chat(self, messages, schema):
        return await model.chat(messages, schema)

    monkeypatch.setattr(OllamaClient, "chat", chat)
    app = create_app(tmp_path / "db")
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = (
                await client.post("/api/conversation", json={"text": "Add lunch"})
            ).json()
            second = (
                await client.post(
                    "/api/conversation",
                    json={
                        "text": "120 INR",
                        "conversation_id": first["conversation_id"],
                    },
                )
            ).json()
            assert first["status"] == "clarification"
            assert second["status"] == "confirmation"
            assert (await client.get("/api/expenses")).json()["expenses"] == []
            saved = await client.post(
                "/api/conversation/confirm", json={"token": second["token"]}
            )
            assert saved.status_code == 200
            assert (
                await client.post(
                    "/api/conversation/confirm", json={"token": second["token"]}
                )
            ).status_code == 409
            rows = (await client.get("/api/expenses")).json()["expenses"]
            assert len(rows) == 1 and rows[0]["amount_minor"] == 12000
