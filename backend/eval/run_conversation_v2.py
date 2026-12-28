"""Evaluate multi-turn conversations against a fixed clock and disposable ledgers."""

import asyncio
import inspect
import json
import tempfile
import time
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from engram.domain_model.dtos.expense import ExpenseInput
from engram.services.capture import CaptureService
from engram.services.conversation import ConversationService
from engram.services.expenses import ExpenseService
from engram.services.ollama import OllamaClient
from engram.storage.database import Database
from engram.storage.sqlite import migrate


def lookup(value: object, path: str) -> object:
    for part in path.split("."):
        if part == "length" and isinstance(value, (list, dict, str)):
            value = len(value)
        elif isinstance(value, list):
            value = value[int(part)]
        elif isinstance(value, dict):
            value = value[part]
        else:
            raise KeyError(path)
    return value


def matches(value: object, expected: object) -> bool:
    if isinstance(expected, dict) and "contains_any" in expected:
        return isinstance(value, str) and any(
            word.casefold() in value.casefold() for word in expected["contains_any"]
        )
    if isinstance(expected, dict) and "contains" in expected:
        return (
            isinstance(value, str)
            and expected["contains"].casefold() in value.casefold()
        )
    if isinstance(expected, dict) and "casefold" in expected:
        return (
            isinstance(value, str)
            and value.casefold() == expected["casefold"].casefold()
        )
    if isinstance(expected, dict) and "decimal" in expected:
        try:
            return Decimal(str(value)) == Decimal(expected["decimal"])
        except InvalidOperation:
            return False
    return value == expected


async def evaluate_case(
    case: dict, clock: date, model: OllamaClient, path: Path
) -> dict:
    migrate(path)
    database = Database(path)
    expenses = ExpenseService(database)
    service = ConversationService(
        expenses, CaptureService(model, lambda: clock), model, lambda: clock
    )
    conversation_id = token = previous_token = None
    results = []
    try:
        if case.get("seed"):
            for day, currency in [
                ("2026-11-15", "INR"),
                ("2026-12-18", "INR"),
                ("2026-12-16", "USD"),
            ]:
                await expenses.create(
                    ExpenseInput(
                        name="bus",
                        amount="10",
                        currency=currency,
                        category="transport",
                        expense_date=day,
                    )
                )
        for turn in case["turns"]:
            start = time.monotonic()
            result = {}
            failures = []
            before = (await expenses.history()).model_dump(mode="json")["expenses"]
            try:
                if "text" in turn:
                    if (
                        "conversation_id"
                        in inspect.signature(service.converse).parameters
                    ):
                        result = await service.converse(turn["text"], conversation_id)
                    else:
                        result = await service.converse(turn["text"])
                    conversation_id = result.get("conversation_id", conversation_id)
                    if result.get("token"):
                        previous_token, token = token, result["token"]
                else:
                    action = turn["action"]
                    selected = previous_token if action == "confirm_previous" else token
                    if selected is None:
                        raise ValueError("No confirmation token available")
                    result = await service.confirm(selected, action == "cancel")
                for key, expected in turn.get("expect", {}).items():
                    try:
                        actual = lookup(result, key)
                        if not matches(actual, expected):
                            failures.append(f"{key}: {actual!r} != {expected!r}")
                    except (KeyError, IndexError, ValueError):
                        failures.append(f"{key}: missing")
                if "expect_error" in turn:
                    failures.append(f"Expected {turn['expect_error']}, got a result")
            except Exception as error:
                if type(error).__name__ != turn.get("expect_error"):
                    failures.append(f"{type(error).__name__}: {error}")
            after = (await expenses.history()).model_dump(mode="json")["expenses"]
            if (
                "text" in turn or turn.get("action") in {"cancel", "confirm_previous"}
            ) and before != after:
                failures.append("Ledger changed without a successful confirmation")
            for key in turn.get("absent", []):
                try:
                    lookup(result, key)
                    failures.append(f"{key}: unexpectedly present")
                except (KeyError, IndexError, ValueError):
                    pass
            count = len(after)
            if count != turn["count"]:
                failures.append(f"ledger count: {count} != {turn['count']}")
            if "ledger" in turn:
                actual_ledger = {str(row["id"]): row["amount_minor"] for row in after}
                if actual_ledger != turn["ledger"]:
                    failures.append(
                        f"ledger amounts: {actual_ledger!r} != {turn['ledger']!r}"
                    )
            results.append(
                {
                    "turn": turn.get("text", turn.get("action")),
                    "seconds": round(time.monotonic() - start, 2),
                    "failures": failures,
                }
            )
    finally:
        await database.close()
    return {"case": case["name"], "turns": results}


async def main(dataset_path: Path | None = None, label: str = "") -> None:
    dataset_path = dataset_path or Path(__file__).parent / "conversation-v2.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    clock = date.fromisoformat(dataset["clock"])
    model = OllamaClient()
    results = []
    with tempfile.TemporaryDirectory() as directory:
        for index, case in enumerate(dataset["cases"]):
            result = await evaluate_case(
                case, clock, model, Path(directory) / f"{index}.db"
            )
            results.append(result)
            print(json.dumps(result), flush=True)
    turns = [turn for result in results for turn in result["turns"]]
    passed = sum(not turn["failures"] for turn in turns)
    cases = sum(all(not turn["failures"] for turn in r["turns"]) for r in results)
    print(
        f"Model: {model.model}; {label}turns: {passed}/{len(turns)}; cases: {cases}/{len(results)}"
    )


if __name__ == "__main__":
    asyncio.run(main())
