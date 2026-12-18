"""Run with uv run --project backend python backend/eval/run_capture.py."""

import asyncio
import json
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

from engram.services.capture import CaptureService
from engram.services.ollama import OllamaClient


async def main():
    cases = json.loads((Path(__file__).parent / "capture-v1.json").read_text())
    model = OllamaClient()
    service = CaptureService(model, lambda: date(2026, 12, 18))
    print(f"Model: {model.model}")
    correct = total = case_passes = 0
    for case in cases:
        start = time.monotonic()
        try:
            result = await service.preview(case["text"])
            checks = [
                result.status == case["status"],
                len(result.records) == len(case["records"]),
            ]
            for expected, actual in zip(case["records"], result.records):
                values = actual.model_dump(mode="json")
                for key, value in expected.items():
                    if key == "amount":
                        checks.append(Decimal(values[key]) == Decimal(value))
                    elif key == "name":
                        checks.append(values[key].casefold() == value.casefold())
                    else:
                        checks.append(values[key] == value)
            checks.extend(
                [False] * (5 * max(0, len(case["records"]) - len(result.records)))
            )
            case_passes += all(checks)
            correct += sum(checks)
            total += len(checks)
            print(
                json.dumps(
                    {
                        "text": case["text"],
                        "seconds": round(time.monotonic() - start, 2),
                        "checks": checks,
                        "result": result.model_dump(mode="json"),
                    }
                )
            )
        except Exception as error:
            total += 2 + 5 * len(case["records"])
            print(f"{case['text']}: {type(error).__name__}: {error}")
    print(
        f"Fields and status: {correct}/{total}; exact cases: {case_passes}/{len(cases)}"
    )


if __name__ == "__main__":
    asyncio.run(main())
