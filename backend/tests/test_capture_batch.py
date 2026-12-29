from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from engram.domain_model.dtos.capture import Extraction, ProposedExpense
from engram.domain_model.dtos.conversation import Route
from engram.domain_model.errors import ConfirmationError
from engram.services.capture import CaptureService
from engram.services.conversation import ConversationService
from engram.services.expenses import ExpenseService
from engram.storage.database import Database
from engram.storage.sqlite import migrate

TODAY = date(2026, 12, 18)


def item(
    name: str | None,
    amount: str | None,
    currency: str | None = "INR",
    day: str | None = "today",
) -> ProposedExpense:
    return ProposedExpense(
        name=name,
        amount=amount,
        currency=currency,
        category="other",
        description=None,
        date_expression=day,
    )


class FakeModel:
    def __init__(self, rows: list[ProposedExpense]) -> None:
        self.rows = rows

    async def generate(self, prompt: str, schema: type) -> Route | Extraction:
        if schema is Route:
            return Route(operation="create")
        assert schema is Extraction
        return Extraction(
            records=[row.model_copy(deep=True) for row in self.rows], clarification=None
        )


def services(
    path: Path, rows: list[ProposedExpense]
) -> tuple[Database, ExpenseService, CaptureService, ConversationService]:
    migrate(path)
    database = Database(path)
    expenses = ExpenseService(database)
    model = FakeModel(rows)
    capture = CaptureService(model, lambda: TODAY)
    conversation = ConversationService(expenses, capture, model, lambda: TODAY)
    return database, expenses, capture, conversation


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("text", "rows", "expected"),
    [
        (
            "Spent 300 INR on groceries and 80 on bus today",
            [item("groceries", "300"), item("bus", "80", None)],
            [
                ("groceries", "300", "INR", "2026-12-18"),
                ("bus", "80", "INR", "2026-12-18"),
            ],
        ),
        (
            "Spent 100 INR on groceries and 100 INR on bus yesterday",
            [
                item("groceries", "100", day="yesterday"),
                item("bus", "100", day="yesterday"),
            ],
            [
                ("groceries", "100", "INR", "2026-12-17"),
                ("bus", "100", "INR", "2026-12-17"),
            ],
        ),
        (
            "Spent 12.50 USD on lunch yesterday and 80 INR on bus today",
            [
                item("lunch", "12.5", "USD", "yesterday"),
                item("bus", "80", "INR", "today"),
            ],
            [
                ("lunch", "12.5", "USD", "2026-12-17"),
                ("bus", "80", "INR", "2026-12-18"),
            ],
        ),
        (
            "Spent 2 coffees for INR 250 and 80 INR on bus today",
            [item("coffees", "250"), item("bus", "80")],
            [
                ("coffees", "250", "INR", "2026-12-18"),
                ("bus", "80", "INR", "2026-12-18"),
            ],
        ),
        (
            "Spent 1,200 INR on groceries, 80 INR on bus today",
            [item("groceries", "1200"), item("bus", "80")],
            [
                ("groceries", "1200", "INR", "2026-12-18"),
                ("bus", "80", "INR", "2026-12-18"),
            ],
        ),
    ],
)
async def test_complete_batch_preserves_each_item(
    tmp_path: Path,
    text: str,
    rows: list[ProposedExpense],
    expected: list[tuple[str, str, str, str]],
) -> None:
    database, expenses, capture, _ = services(tmp_path / "db", rows)
    try:
        result = await capture.preview(text)
        assert result.status == "ready", result.clarification
        assert [
            (r.name, Decimal(r.amount), r.currency.value, r.expense_date.isoformat())
            for r in result.records
        ] == [
            (name, Decimal(amount), currency, day)
            for name, amount, currency, day in expected
        ]
        assert (await expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("text", "rows"),
    [
        (
            "Spent 300 INR on groceries and 80 on bus today",
            [item("groceries and 80 on bus", "300")],
        ),
        ("Spent 300 INR on groceries. 80 for bus today", [item("groceries", "300")]),
        (
            "Spent 300 INR on groceries plus 80 for bus today",
            [item("groceries", "300")],
        ),
        (
            "Spent 100 USD for lunch and $80 for taxi today",
            [item("lunch", "100", "USD"), item("taxi", "80", "USD")],
        ),
        (
            "Spent 100 USD for lunch and 80 INR for taxi today",
            [item("lunch", "100", "INR"), item("taxi", "80", "INR")],
        ),
        (
            "Spent 300 INR on groceries and 80 INR on bus today",
            [item("groceries", "300")],
        ),
        ("Spent 300 INR on groceries and 80 on bus today", [item("groceries", "300")]),
        (
            "Spent 300 INR on groceries and paid for the bus today",
            [item("groceries", "300")],
        ),
        (
            "Spent 300 INR on groceries and paid for the bus today",
            [item("groceries", "300"), item("bus", "80")],
        ),
        (
            "Spent 300 INR on groceries and 80 INR on bus today",
            [item("groceries", "300"), item("bus", "80"), item("taxi", "10")],
        ),
        (
            "Spent 300 INR on groceries and 80 INR on bus today",
            [item("groceries", "300"), item("groceries", "300")],
        ),
        (
            "Spent 300 INR on groceries and 80 INR on bus today",
            [item("groceries", "80"), item("bus", "300")],
        ),
        (
            "Spent 300 INR on groceries and 80 INR on bus today",
            [item("groceries", "300"), item("taxi", "80")],
        ),
        (
            "Spent 300 INR on groceries and 80 INR on bus today",
            [item("groceries", "300"), item(None, "80")],
        ),
        (
            "Spent 300 INR on groceries and 80 INR on bus today",
            [item("groceries", "300"), item("bus", None)],
        ),
        (
            "Spent 300 INR on groceries yesterday and 80 USD on bus today",
            [
                item("groceries", "300", "INR", "today"),
                item("bus", "80", "USD", "yesterday"),
            ],
        ),
        (
            "Spent 300 INR on groceries yesterday and 80 USD on bus today",
            [
                item("groceries", "300", "USD", "yesterday"),
                item("bus", "80", "INR", "today"),
            ],
        ),
        (
            "Spent 2 coffees for INR 250 and 80 INR on bus today",
            [item("coffees", "2"), item("bus", "80")],
        ),
    ],
)
async def test_incomplete_or_mismatched_batch_never_creates_a_draft(
    tmp_path: Path, text: str, rows: list[ProposedExpense]
) -> None:
    database, expenses, capture, conversation = services(tmp_path / "db", rows)
    try:
        preview = await capture.preview(text)
        assert preview.status == "clarification"
        assert preview.records == []
        result = await conversation.converse(text)
        assert result["status"] == "clarification"
        assert "token" not in result
        assert conversation.conversations[result["conversation_id"]].draft is None
        assert not conversation.pending
        assert (await expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("text", "row", "day"),
    [
        (
            "Yesterday, I paid 120 INR for lunch",
            item("lunch", "120", day="yesterday"),
            "2026-12-17",
        ),
        (
            "Paid 120 INR for bread and butter today",
            item("bread and butter", "120"),
            "2026-12-18",
        ),
        ("Spent 250 INR on cab, today", item("cab", "250"), "2026-12-18"),
    ],
)
async def test_single_expense_with_comma_or_conjunction(
    tmp_path: Path, text: str, row: ProposedExpense, day: str
) -> None:
    database, expenses, capture, conversation = services(tmp_path / "db", [row])
    try:
        preview = await capture.preview(text)
        assert preview.status == "ready", preview.clarification
        assert preview.records[0].name == row.name
        assert preview.records[0].expense_date.isoformat() == day
        result = await conversation.converse(text)
        assert result["status"] == "confirmation", result
        assert result["arguments"]["records"][0]["name"] == row.name
        assert (await expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("currency", "status"),
    [("INR", "clarification"), (None, "ready"), ("USD", "ready")],
)
async def test_single_capture_uses_only_explicit_currency(
    tmp_path: Path, currency: str | None, status: str
) -> None:
    database, expenses, capture, _ = services(
        tmp_path / "db", [item("lunch", "100", currency)]
    )
    try:
        preview = await capture.preview("Spent 100 USD for lunch today")
        assert preview.status == status
        if status == "ready":
            assert preview.records[0].currency.value == "USD"
        else:
            assert preview.records == []
        assert (await expenses.history()).expenses == []
    finally:
        await database.close()


@pytest.mark.anyio
async def test_batch_confirmation_is_atomic_and_single_use(tmp_path: Path) -> None:
    rows = [item("groceries", "300"), item("bus", "80")]
    database, expenses, _, conversation = services(tmp_path / "db", rows)
    try:
        text = "Spent 300 INR on groceries and 80 INR on bus today"
        first = await conversation.converse(text)
        assert first["status"] == "confirmation"
        rows[:] = [item("groceries", "300")]
        incomplete = await conversation.converse(text, first["conversation_id"])
        assert incomplete["status"] == "clarification"
        assert "token" not in incomplete
        assert conversation.conversations[first["conversation_id"]].draft is None
        with pytest.raises(ConfirmationError):
            await conversation.confirm(first["token"])
        rows[:] = [item("groceries", "300"), item("bus", "80")]
        second = await conversation.converse(text, first["conversation_id"])
        assert second["status"] == "confirmation"
        assert (await expenses.history()).expenses == []
        with pytest.raises(ConfirmationError):
            await conversation.confirm(first["token"])
        saved = await conversation.confirm(second["token"])
        assert len(saved["data"]) == 2
        assert sorted(r.amount_minor for r in (await expenses.history()).expenses) == [
            8000,
            30000,
        ]
        with pytest.raises(ConfirmationError):
            await conversation.confirm(second["token"])
        assert len((await expenses.history()).expenses) == 2
    finally:
        await database.close()
