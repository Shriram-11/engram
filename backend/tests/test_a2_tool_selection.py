import asyncio
import importlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import BaseModel

from engram.domain_model.expense_values import Category


class FakeDecision(BaseModel):
    operation: str
    clarification: str | None = None


class DraftExpense(BaseModel):
    category: str | None = None
    name: str | None = None


class CategoryDecision(FakeDecision):
    records: list[DraftExpense]
    category: Category | None = None


class FakeConversationService:
    async def _converse_locked(
        self, text: str, conversation_id: str, state: dict[str, Any]
    ) -> None:
        messages = [
            {"role": "system", "content": "Archived system instruction."},
            *state["messages"],
            {"role": "user", "content": text},
        ]
        await self.model.chat(messages, FakeDecision)


def test_a2_prompt_arms_send_only_the_requested_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "eval"))
    benchmark = importlib.import_module("run_a2_tool_selection")
    requests: list[dict[str, Any]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(
                200, json={"models": [{"name": name} for name in benchmark.MODELS]}
            )
        assert request.url.path == "/api/chat"
        requests.append(json.loads(request.content))
        return httpx.Response(
            200, json={"message": {"content": '{"operation":"unsupported"}'}}
        )

    client_type = httpx.AsyncClient
    transport = httpx.MockTransport(handle)

    def make_client(**kwargs: Any) -> httpx.AsyncClient:
        return client_type(transport=transport, **kwargs)

    monkeypatch.setattr(
        benchmark.httpx,
        "AsyncClient",
        make_client,
    )
    assert asyncio.run(benchmark.run(FakeConversationService, FakeDecision)) == 0
    archived = requests.copy()
    requests.clear()
    assert (
        asyncio.run(
            benchmark.run(
                FakeConversationService, FakeDecision, prompt="missing-amount"
            )
        )
        == 0
    )

    assert (
        len(archived) == len(requests) == len(benchmark.MODELS) * len(benchmark.CASES)
    )
    sentence = (
        " For a new purchase with no stated price, keep the supplied details in a "
        "create record, set amount to null and ask how much it cost in clarification."
    )
    for index, (baseline, treatment) in enumerate(zip(archived, requests, strict=True)):
        case = benchmark.CASES[index % len(benchmark.CASES)]
        model = benchmark.MODELS[index // len(benchmark.CASES)]
        expected_messages = [
            {"role": "system", "content": "Archived system instruction."},
            *case.get("state", {}).get("messages", []),
            {"role": "user", "content": case["text"]},
        ]
        assert baseline == {
            "model": model,
            "messages": expected_messages,
            "stream": False,
            "format": FakeDecision.model_json_schema(),
            "options": {"temperature": 0},
        }
        expected_messages[0]["content"] += sentence
        assert treatment == {**baseline, "messages": expected_messages}


def test_a2_category_enum_changes_only_the_wire_category(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "eval"))
    benchmark = importlib.import_module("run_a2_tool_selection")
    original_schema = CategoryDecision.model_json_schema()
    assert benchmark.wire_schema(CategoryDecision, "discriminated") == original_schema
    expected_schema = deepcopy(original_schema)
    category = expected_schema["$defs"]["DraftExpense"]["properties"]["category"]
    assert category["anyOf"] == [{"type": "string"}, {"type": "null"}]
    category["anyOf"][0] = {"$ref": "#/$defs/Category"}
    assert expected_schema["$defs"]["Category"]["enum"] == [
        item.value for item in Category
    ]
    assert benchmark.wire_schema(CategoryDecision, "category-enum") == expected_schema
    assert CategoryDecision.model_json_schema() == original_schema
    assert CategoryDecision.model_validate({"operation": "create", "records": [{}]})
    assert CategoryDecision.model_validate(
        {"operation": "create", "records": [{"category": None}]}
    )
    assert CategoryDecision.model_validate(
        {"operation": "create", "records": [{"category": "unrestricted"}]}
    )
