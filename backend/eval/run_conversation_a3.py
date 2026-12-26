"""Run A.3 supplemental cases independently of the 24-turn v2 baseline."""

import asyncio
import json
import tempfile
from datetime import date
from pathlib import Path

from run_conversation_v2 import evaluate_case

from engram.services.ollama import OllamaClient


async def main() -> None:
    dataset = json.loads(
        (Path(__file__).parent / "conversation-a3.json").read_text(encoding="utf-8")
    )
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
    cases = sum(
        all(not turn["failures"] for turn in result["turns"]) for result in results
    )
    print(
        f"Model: {model.model}; A.3 turns: {passed}/{len(turns)}; cases: {cases}/{len(results)}"
    )


if __name__ == "__main__":
    asyncio.run(main())
