from datetime import date
from decimal import Decimal

import httpx
import pytest

from engram.domain_model.dtos.conversation import (
    Filters,
    MutationArgs,
    Route,
    TargetArgs,
)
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


class MutationModel:
    def __init__(self) -> None:
        self.requests = {
            "Change bus amount to 25 INR": (
                "edit",
                MutationArgs(filters=Filters(name="bus"), patch={"amount": "25"}),
            ),
            "Delete bus": ("delete", TargetArgs(filters=Filters(name="bus"))),
            "Change expense 3 amount to 30 INR": (
                "edit",
                MutationArgs(identifier=3, patch={"amount": "30"}),
            ),
            "List expenses": ("list", Filters()),
        }

    async def generate(self, prompt: str, schema: type) -> object:
        text = prompt.rsplit("Request: ", 1)[-1]
        if text not in self.requests:
            if schema is Route:
                return Route(operation="clarify")
            raise AssertionError(text)
        operation, arguments = self.requests[text]
        return Route(operation=operation) if schema is Route else arguments


async def make_service(path) -> tuple[ConversationService, Database]:
    def clock() -> date:
        return date(2026, 12, 18)

    migrate(path)
    database = Database(path)
    expenses = ExpenseService(database)
    for name, amount, day in [
        ("bus", "10", "2026-12-15"),
        ("bus", "20", "2026-12-16"),
        ("coffee", "30", "2026-12-18"),
    ]:
        await expenses.create(
            ExpenseInput(name=name, amount=amount, category="other", expense_date=day)
        )
    model = MutationModel()
    return ConversationService(
        expenses, CaptureService(model, clock), model, clock
    ), database


async def ledger(service: ConversationService) -> dict[int, int]:
    return {
        row.id: row.amount_minor for row in (await service.expenses.history()).expenses
    }


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["edit", "delete"])
async def test_candidate_selection_preserves_operation_and_writes_only_on_confirm(
    tmp_path, operation
):
    service, database = await make_service(tmp_path / "db")
    try:
        text = "Change bus amount to 25 INR" if operation == "edit" else "Delete bus"
        ambiguous = await service.converse(text)
        assert ambiguous["status"] == "clarification" and ambiguous["tool"] == operation
        assert {row["id"] for row in ambiguous["candidates"]} == {1, 2}
        assert await ledger(service) == {1: 1000, 2: 2000, 3: 3000}
        preview = await service.converse("#1", ambiguous["conversation_id"])
        assert preview["status"] == "confirmation" and preview["tool"] == operation
        assert preview["before"]["id"] == 1
        if operation == "edit":
            assert Decimal(preview["after"]["amount"]) == Decimal("25")
        assert await ledger(service) == {1: 1000, 2: 2000, 3: 3000}
        await service.confirm(preview["token"])
        with pytest.raises(ConfirmationError):
            await service.confirm(preview["token"])
        expected = (
            {1: 2500, 2: 2000, 3: 3000} if operation == "edit" else {2: 2000, 3: 3000}
        )
        assert await ledger(service) == expected
    finally:
        await database.close()


@pytest.mark.anyio
async def test_candidate_ids_are_scoped_to_displayed_chat(tmp_path):
    service, database = await make_service(tmp_path / "db")
    try:
        ambiguous = await service.converse("Delete bus")
        other = await service.converse("#1")
        assert other["conversation_id"] != ambiguous["conversation_id"]
        assert other["status"] == "clarification" and "token" not in other
        outside = await service.converse("#3", ambiguous["conversation_id"])
        assert outside["status"] == "clarification" and "token" not in outside
        assert await ledger(service) == {1: 1000, 2: 2000, 3: 3000}
    finally:
        await database.close()


@pytest.mark.anyio
async def test_new_ambiguous_mutation_revokes_previous_preview_and_replaces_selection(
    tmp_path,
):
    service, database = await make_service(tmp_path / "db")
    try:
        first = await service.converse("Change expense 3 amount to 30 INR")
        assert first["status"] == "confirmation"
        ambiguous = await service.converse("Delete bus", first["conversation_id"])
        assert ambiguous["status"] == "clarification"
        with pytest.raises(ConfirmationError):
            await service.confirm(first["token"])
        preview = await service.converse("#2", first["conversation_id"])
        assert preview["status"] == "confirmation" and preview["tool"] == "delete"
        assert preview["before"]["id"] == 2
        assert await ledger(service) == {1: 1000, 2: 2000, 3: 3000}
        await service.confirm(preview["token"])
        assert await ledger(service) == {1: 1000, 3: 3000}
    finally:
        await database.close()


@pytest.mark.anyio
async def test_new_ambiguous_mutation_replaces_previous_selection(tmp_path):
    service, database = await make_service(tmp_path / "db")
    try:
        first = await service.converse("Change bus amount to 25 INR")
        second = await service.converse("Delete bus", first["conversation_id"])
        assert second["status"] == "clarification" and second["tool"] == "delete"
        preview = await service.converse("#1", first["conversation_id"])
        assert preview["status"] == "confirmation" and preview["tool"] == "delete"
        assert preview["before"]["id"] == 1
        assert await ledger(service) == {1: 1000, 2: 2000, 3: 3000}
        await service.confirm(preview["token"])
        assert await ledger(service) == {2: 2000, 3: 3000}
    finally:
        await database.close()


@pytest.mark.anyio
async def test_read_preserves_selection_and_stale_snapshot_rejects_confirm(tmp_path):
    service, database = await make_service(tmp_path / "db")
    try:
        ambiguous = await service.converse("Change bus amount to 25 INR")
        read = await service.converse("List expenses", ambiguous["conversation_id"])
        assert read["status"] == "completed"
        preview = await service.converse("#1", ambiguous["conversation_id"])
        assert preview["status"] == "confirmation"
        assert Decimal(preview["after"]["amount"]) == Decimal("25")
        await service.expenses.update(
            1,
            ExpenseInput(
                name="bus", amount="11", category="other", expense_date="2026-12-15"
            ),
        )
        with pytest.raises(ConfirmationError):
            await service.confirm(preview["token"])
        assert await ledger(service) == {1: 1100, 2: 2000, 3: 3000}
    finally:
        await database.close()


@pytest.mark.anyio
async def test_deleted_or_expired_candidate_cannot_be_selected(tmp_path):
    service, database = await make_service(tmp_path / "db")
    try:
        ambiguous = await service.converse("Delete bus")
        assert await service.expenses.delete(1)
        missing = await service.converse("#1", ambiguous["conversation_id"])
        assert missing["status"] == "clarification" and "token" not in missing
        service.conversations[ambiguous["conversation_id"]].expires = 0
        expired = await service.converse("#2", ambiguous["conversation_id"])
        assert expired["status"] == "clarification" and "token" not in expired
        assert await ledger(service) == {2: 2000, 3: 3000}
    finally:
        await database.close()


@pytest.mark.anyio
async def test_changed_candidate_cannot_be_selected_from_old_list(tmp_path):
    service, database = await make_service(tmp_path / "db")
    try:
        ambiguous = await service.converse("Change bus amount to 25 INR")
        await service.expenses.update(
            1,
            ExpenseInput(
                name="bus", amount="11", category="other", expense_date="2026-12-15"
            ),
        )
        result = await service.converse("#1", ambiguous["conversation_id"])
        assert result["status"] == "clarification" and "token" not in result
        assert await ledger(service) == {1: 1100, 2: 2000, 3: 3000}
    finally:
        await database.close()


@pytest.mark.anyio
async def test_http_candidate_selection_requires_same_conversation(
    tmp_path, monkeypatch
):
    from engram.main import create_app

    model = MutationModel()

    async def generate(self, prompt, schema):
        return await model.generate(prompt, schema)

    monkeypatch.setattr(OllamaClient, "generate", generate)
    app = create_app(tmp_path / "db")
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            for amount in ("10", "20"):
                response = await client.post(
                    "/api/expenses",
                    json={
                        "name": "bus",
                        "amount": amount,
                        "category": "other",
                        "expense_date": "2026-12-15",
                    },
                )
                assert response.status_code == 201
            ambiguous = (
                await client.post("/api/conversation", json={"text": "Delete bus"})
            ).json()
            other = (await client.post("/api/conversation", json={"text": "#1"})).json()
            assert other["status"] == "clarification" and "token" not in other
            preview = (
                await client.post(
                    "/api/conversation",
                    json={
                        "text": "#1",
                        "conversation_id": ambiguous["conversation_id"],
                    },
                )
            ).json()
            assert preview["status"] == "confirmation" and preview["before"]["id"] == 1
            assert len((await client.get("/api/expenses")).json()["expenses"]) == 2
            saved = await client.post(
                "/api/conversation/confirm", json={"token": preview["token"]}
            )
            assert saved.status_code == 200 and saved.json()["data"]["deleted_id"] == 1
            assert (
                await client.post(
                    "/api/conversation/confirm", json={"token": preview["token"]}
                )
            ).status_code == 409
            rows = (await client.get("/api/expenses")).json()["expenses"]
            assert (
                len(rows) == 1
                and rows[0]["id"] == 2
                and rows[0]["amount_minor"] == 2000
            )
