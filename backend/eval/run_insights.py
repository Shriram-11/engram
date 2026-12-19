"""Evaluate grounded insight selection using fixed synthetic data and local Ollama."""

import asyncio
import json
import tempfile
import time
from datetime import date
from pathlib import Path

from engram.domain_model.dtos.expense import ExpenseInput
from engram.domain_model.dtos.expense_filters import ExpenseFilters
from engram.services.expense_analytics import ExpenseAnalyticsService
from engram.services.expense_filters import ExpenseFilterService
from engram.services.expense_insights import ExpenseInsightsService
from engram.services.expenses import ExpenseService
from engram.services.ollama import OllamaClient
from engram.storage.database import Database
from engram.storage.sqlite import migrate


async def main() -> int:
    dataset = json.loads((Path(__file__).parent / "insights-v1.json").read_text())
    today = date.fromisoformat(dataset["today"])
    model = OllamaClient()
    print(f"Model: {model.model}")
    correct = checked = exact = 0
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "insights.db"
        migrate(path)
        database = Database(path)
        try:
            await ExpenseService(database).create_many(
                [ExpenseInput.model_validate(item) for item in dataset["expenses"]]
            )
            service = ExpenseInsightsService(
                ExpenseAnalyticsService(database, ExpenseFilterService()), model
            )
            for case in dataset["cases"]:
                start = time.monotonic()
                result = await service.insights(
                    ExpenseFilters.model_validate(case["filters"]), today
                )
                allowed = case["allowed"]
                ids = [bullet.evidence_id for bullet in result.bullets]
                checks = {
                    "source": result.source == case["source"],
                    "count": min(3, len(allowed)) <= len(ids) <= min(5, len(allowed)),
                    "unique": len(ids) == len(set(ids)),
                    "grounded": all(
                        allowed.get(bullet.evidence_id) == bullet.text
                        for bullet in result.bullets
                    ),
                    "currencies": sorted(
                        {identifier.split(".")[0] for identifier in ids}
                    )
                    == case["currencies"],
                }
                matched = all(checks.values())
                exact += matched
                checked += len(checks)
                correct += sum(checks.values())
                print(
                    json.dumps(
                        {
                            "case": case["name"],
                            "seconds": round(time.monotonic() - start, 2),
                            "checks": checks,
                            "result": result.model_dump(mode="json"),
                        }
                    )
                )
        finally:
            await database.close()
    print(f"Checks: {correct}/{checked}; exact cases: {exact}/{len(dataset['cases'])}")
    return 0 if exact == len(dataset["cases"]) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
