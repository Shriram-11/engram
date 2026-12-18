"""Evaluate conversation routing with synthetic data in a disposable database."""

import asyncio
import json
import tempfile
import time
from datetime import date
from pathlib import Path

from engram.domain_model.dtos.expense import ExpenseInput
from engram.services.capture import CaptureService
from engram.services.conversation import ConversationService
from engram.services.expenses import ExpenseService
from engram.services.ollama import OllamaClient
from engram.storage.database import Database
from engram.storage.sqlite import migrate


async def main():
    cases = json.loads((Path(__file__).parent / "conversation-v1.json").read_text())
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "eval.db"
        migrate(path)
        db = Database(path)
        expenses = ExpenseService(db)
        for day, currency in [
            ("2026-11-15", "INR"),
            ("2026-12-15", "INR"),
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
        model = OllamaClient()
        service = ConversationService(
            expenses,
            CaptureService(model, lambda: date(2026, 12, 18)),
            model,
            lambda: date(2026, 12, 18),
        )
        correct = checks_correct = checks_total = 0
        print(f"Model: {model.model}")
        for case in cases:
            start = time.monotonic()
            try:
                result = await service.converse(case["text"])
                checks = [result.get("tool") == case["tool"]]
                for path, expected in case["expected"].items():
                    value = result
                    try:
                        for part in path.split("."):
                            if part == "length":
                                value = len(value)
                            elif isinstance(value, list):
                                value = value[int(part)]
                            else:
                                value = value[part]
                        checks.append(value == expected)
                    except (KeyError, IndexError, TypeError, ValueError):
                        checks.append(False)
                matched = all(checks)
                checks_correct += sum(checks)
                checks_total += len(checks)
                correct += matched
                result.pop("token", None)
                print(
                    json.dumps(
                        {
                            "text": case["text"],
                            "seconds": round(time.monotonic() - start, 2),
                            "matched": matched,
                            "result": result,
                        }
                    )
                )
            except Exception as error:
                checks_total += 1 + len(case["expected"])
                print(
                    json.dumps(
                        {
                            "text": case["text"],
                            "error": f"{type(error).__name__}: {error}",
                        }
                    )
                )
        print(
            f"Checks: {checks_correct}/{checks_total}; exact cases: {correct}/{len(cases)}"
        )
        await db.close()


if __name__ == "__main__":
    asyncio.run(main())
