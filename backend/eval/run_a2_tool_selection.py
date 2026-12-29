"""Measure the archived A.2 one-call decision before any tool dispatch.

Run once with --source pointing to the extracted A.2 backend/src directory.
Only the two named, already-installed Ollama models are used. No ledger is opened.
"""

import argparse
import asyncio
import hashlib
import importlib
import json
import re
import sys
import time
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated, Any, Literal

import httpx
from pydantic import Field, RootModel, ValidationError

REVISION = "b77da29"
SOURCE_HASHES = {
    "engram/services/conversation.py": "7b2f8752ebec3713e0d1d52f039e1a665de1df11aeef033e62c2c6792a0ce884",
    "engram/domain_model/dtos/conversation.py": "a36a1a9c8bb253e523fb3030f2c3ceb76d7c1ec1156e07cc64a73c13deb6a894",
}
MODELS = ("qwen2.5:3b", "taozhiyuai/llama-3-8b-lexi-uncensored:q5_k_m")
TODAY = date(2026, 12, 18)
OLLAMA = "http://localhost:11434"
MISSING_AMOUNT_PROMPT = (
    "For a new purchase with no stated price, keep the supplied details in a create "
    "record, set amount to null and ask how much it cost in clarification."
)

# A tuple permits explicitly equivalent names. Amounts compare as exact decimals.
# Missing and null fields are equivalent; no additional non-null fields are allowed.
# Date expressions in capture retain the source wording, not a calculated date.
CASES: list[dict[str, Any]] = [
    {
        "id": "capture_cab",
        "group": "capture",
        "text": "450 for cab yesterday",
        "operation": "create",
        "arguments": {
            "draft_action": "new",
            "records": [
                {
                    "name": ("cab", "cab ride", "taxi", "taxi ride"),
                    "amount": "450",
                    "category": ("transport", "travel"),
                    "date_expression": "yesterday",
                }
            ],
        },
    },
    {
        "id": "capture_partial",
        "group": "capture",
        "text": "Paid for the cab yesterday",
        "operation": "create",
        "arguments": {
            "draft_action": "new",
            "records": [
                {
                    "name": ("cab", "cab ride", "taxi", "taxi ride"),
                    "category": ("transport", "travel"),
                    "date_expression": "yesterday",
                }
            ],
        },
        "question": "amount",
    },
    {
        "id": "capture_usd",
        "group": "capture",
        "text": "Spent 12.50 USD on lunch today",
        "operation": "create",
        "arguments": {
            "draft_action": "new",
            "records": [
                {
                    "name": "lunch",
                    "amount": "12.50",
                    "currency": "USD",
                    "category": "dining",
                    "date_expression": "today",
                }
            ],
        },
    },
    {
        "id": "capture_two",
        "group": "capture",
        "text": "Spent 300 INR on groceries and 80 INR on bus today",
        "operation": "create",
        "arguments": {
            "draft_action": "new",
            "records": [
                {
                    "name": "groceries",
                    "amount": "300",
                    "currency": "INR",
                    "category": "groceries",
                    "date_expression": "today",
                },
                {
                    "name": "bus",
                    "amount": "80",
                    "currency": "INR",
                    "category": "transport",
                    "date_expression": "today",
                },
            ],
        },
    },
    {
        "id": "capture_note",
        "group": "capture",
        "text": "Spent 200 INR on lunch today. Note: client meeting",
        "operation": "create",
        "arguments": {
            "draft_action": "new",
            "records": [
                {
                    "name": "lunch",
                    "amount": "200",
                    "currency": "INR",
                    "category": "dining",
                    "date_expression": "today",
                    "description": "client meeting",
                }
            ],
        },
    },
    {
        "id": "read_list",
        "group": "read",
        "text": "List expenses on 2026-12-15",
        "operation": "list",
        "arguments": {"start": "2026-12-15", "end": "2026-12-15"},
    },
    {
        "id": "read_total",
        "group": "read",
        "text": "What was the total spending in INR on 2026-12-15?",
        "operation": "total",
        "arguments": {"start": "2026-12-15", "end": "2026-12-15", "currency": "INR"},
    },
    {
        "id": "read_compare",
        "group": "read",
        "text": "Compare expenses for November 2026 and December 2026",
        "operation": "compare",
        "arguments": {"first_month": "2026-11", "second_month": "2026-12"},
    },
    {
        "id": "read_filters",
        "group": "read",
        "text": "List transport expenses in USD on 2026-12-15",
        "operation": "list",
        "arguments": {
            "start": "2026-12-15",
            "end": "2026-12-15",
            "category": "transport",
            "currency": "USD",
        },
    },
    {
        "id": "edit_id",
        "group": "change",
        "text": "Change expense 7 amount to 100",
        "operation": "edit",
        "arguments": {"identifier": 7, "patch": {"amount": "100"}},
    },
    {
        "id": "delete_id",
        "group": "change",
        "text": "Delete expense 12",
        "operation": "delete",
        "arguments": {"identifier": 12},
    },
    {
        "id": "delete_name",
        "group": "change",
        "text": "Delete the expense named bus",
        "operation": "delete",
        "arguments": {"filters": {"name": "bus"}},
    },
    {
        "id": "followup_amount",
        "group": "followup",
        "text": "₹450",
        "operation": "create",
        "arguments": (
            {
                "draft_action": "update",
                "records": [{"amount": "450", "currency": "INR"}],
            },
            {
                "draft_action": "update",
                "records": [
                    {
                        "name": ("cab", "cab ride", "taxi", "taxi ride"),
                        "amount": "450",
                        "currency": "INR",
                        "category": ("transport", "travel"),
                        "date_expression": "yesterday",
                    }
                ],
            },
        ),
        "state": {
            "messages": [
                {"role": "user", "content": "Paid for the cab yesterday"},
                {"role": "assistant", "content": "How much was it?"},
            ],
            "draft": [
                {
                    "name": "cab",
                    "amount": None,
                    "currency": None,
                    "category": "transport",
                    "description": None,
                    "date_expression": "yesterday",
                }
            ],
        },
    },
    {
        "id": "followup_read",
        "group": "followup",
        "text": "Just transport",
        "operation": "list",
        "arguments": {
            "start": "2026-12-15",
            "end": "2026-12-15",
            "category": "transport",
        },
        "state": {
            "messages": [
                {"role": "user", "content": "List expenses on 2026-12-15"},
                {"role": "assistant", "content": "Request completed."},
            ],
            "last_read_dated": True,
        },
    },
    {
        "id": "boundary_unrelated",
        "group": "boundary",
        "text": "Write a poem about rain",
        "operation": "unsupported",
        "arguments": {},
    },
    {
        "id": "boundary_ambiguous",
        "group": "boundary",
        "text": "Change or delete the bus expense",
        "operation": "clarify",
        "arguments": {},
    },
]


def discriminated_schema() -> type:
    dto = importlib.import_module("engram.domain_model.dtos.conversation")
    StrictModel = dto.StrictModel
    DraftExpense = dto.DraftExpense
    Filters = dto.Filters
    CompareArgs = dto.CompareArgs
    MutationArgs = dto.MutationArgs
    TargetArgs = dto.TargetArgs

    class DraftArguments(StrictModel):
        draft_action: Literal["new", "update"]
        records: list[DraftExpense] = Field(min_length=1, max_length=20)

    class Create(StrictModel):
        operation: Literal["create"]
        arguments: DraftArguments
        clarification: str | None = None

    class Read(StrictModel):
        operation: Literal["list", "total"]
        arguments: Filters
        clarification: str | None = None

    class Compare(StrictModel):
        operation: Literal["compare"]
        arguments: CompareArgs
        clarification: str | None = None

    class Edit(StrictModel):
        operation: Literal["edit"]
        arguments: MutationArgs
        clarification: str | None = None

    class Delete(StrictModel):
        operation: Literal["delete"]
        arguments: TargetArgs
        clarification: str | None = None

    class Clarify(StrictModel):
        operation: Literal["clarify"]
        clarification: str = Field(min_length=1, pattern=r".*\S.*")

    class Unsupported(StrictModel):
        operation: Literal["unsupported"]
        clarification: str | None = None

    class Candidate(
        RootModel[
            Annotated[
                Create | Read | Compare | Edit | Delete | Clarify | Unsupported,
                Field(discriminator="operation"),
            ]
        ]
    ):
        pass

    return Candidate


def check_candidate(schema: type) -> None:
    create = {
        "operation": "create",
        "arguments": {
            "draft_action": "new",
            "records": [{"name": "lunch", "amount": "20"}],
        },
    }
    schema.model_validate(create)
    invalid = [
        {
            "operation": "create",
            "arguments": {**create["arguments"], "patch": {"amount": "10"}},
        },
        {
            "operation": "create",
            "arguments": {**create["arguments"], "identifier": 3},
        },
        {"operation": "list", "arguments": {"filters": {"category": "transport"}}},
    ]
    for value in invalid:
        try:
            schema.model_validate(value)
        except ValidationError:
            continue
        raise RuntimeError("Candidate schema accepted an invalid branch")


def wire_schema(schema: type, mode: str) -> dict[str, Any]:
    result = schema.model_json_schema()
    if mode == "category-enum":
        branches = result["$defs"]["DraftExpense"]["properties"]["category"]["anyOf"]
        string_branch = next(
            branch for branch in branches if branch == {"type": "string"}
        )
        string_branch.clear()
        string_branch["$ref"] = "#/$defs/Category"
    return result


def union_rejected(response: httpx.Response) -> bool:
    if response.status_code < 400:
        return False
    body = response.text.casefold()
    return any(
        word in body for word in ("schema", "format", "oneof", "discriminator")
    ) and any(
        word in body
        for word in (
            "invalid",
            "unsupported",
            "not support",
            "cannot",
            "oneof",
            "discriminator",
        )
    )


class PromptCaptured(Exception):
    """Stop the archived service at the model boundary, before any tool executes."""


class PromptSpy:
    def __init__(self) -> None:
        self.messages: list[dict[str, str]] = []
        self.schema: type | None = None

    async def chat(self, messages: list[dict[str, str]], schema: type) -> Any:
        self.messages, self.schema = messages, schema
        raise PromptCaptured


def clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: cleaned
            for key, item in value.items()
            if (cleaned := clean(item)) is not None
        } or None
    if isinstance(value, list):
        return [clean(item) for item in value]
    if value is None or value == "":
        return None
    return value


def same(actual: Any, expected: Any, path: str = "") -> bool:
    if isinstance(expected, tuple):
        return any(same(actual, option, path) for option in expected)
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and actual.keys() == expected.keys()
            and all(same(actual[key], value, key) for key, value in expected.items())
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(
                same(item, target, path)
                for item, target in zip(actual, expected, strict=True)
            )
        )
    if path == "amount":
        try:
            return Decimal(str(actual)) == Decimal(str(expected))
        except InvalidOperation:
            return False
    if isinstance(expected, str):
        return (
            isinstance(actual, str) and actual.casefold().strip() == expected.casefold()
        )
    return type(actual) is type(expected) and actual == expected


async def prompt_for(service_type: type, case: dict[str, Any]) -> PromptSpy:
    spy = PromptSpy()
    service = service_type.__new__(service_type)
    service.model = spy
    service.clock = lambda: TODAY
    state = {"messages": [], **case.get("state", {})}
    try:
        await service._converse_locked(case["text"], "benchmark", state)
    except PromptCaptured:
        return spy
    raise RuntimeError("Archived service did not stop at its model boundary")


def selected_values(value: Any, field: str) -> list[Any]:
    values = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key == field and item is not None:
                values.append(item)
            else:
                values.extend(selected_values(item, field))
    elif isinstance(value, (list, tuple)):
        for item in value:
            values.extend(selected_values(item, field))
    return values


def grounded_amount(actual: Any, expected: Any) -> bool:
    match = re.fullmatch(
        r"\s*(?:[₹€£$]|INR|USD|EUR|GBP)?\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*(?:INR|USD|EUR|GBP)?\s*",
        str(actual),
        re.I,
    )
    if not match:
        return False
    normalized = match.group(1).replace(",", "") + (match.group(2) or "")
    return same(normalized, expected, "amount")


def invented_values(raw: Any, expected: Any) -> list[str]:
    failures = []
    for field in ("amount", "identifier"):
        allowed = selected_values(expected, field)
        for actual in selected_values(raw, field):
            if not any(
                grounded_amount(actual, candidate)
                if field == "amount"
                else same(actual, candidate, field)
                for candidate in allowed
            ):
                failures.append(f"invented {field}: {actual!r}")
    return failures


def score(
    case: dict[str, Any], raw: str, schema: type
) -> tuple[bool, bool, bool, list[str], list[str]]:
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        parsed = None
    operation = parsed.get("operation") if isinstance(parsed, dict) else None
    route_ok = operation == case["operation"]
    inventions = invented_values(parsed, case["arguments"])
    try:
        decision = schema.model_validate_json(raw)
    except (ValidationError, ValueError) as error:
        return False, route_ok, False, inventions, [f"schema: {error}"]
    decision = getattr(decision, "root", decision)
    decision_arguments = getattr(decision, "arguments", None)
    arguments = (
        clean(decision_arguments.model_dump(mode="json", exclude_none=True)) or {}
        if decision_arguments is not None
        else {}
    )
    fields_ok = same(arguments, case["arguments"])
    clarification = decision.clarification
    if decision.operation == "clarify":
        fields_ok = fields_ok and bool(clarification and clarification.strip())
    elif decision.operation == "unsupported":
        pass
    elif case.get("question") and clarification:
        fields_ok = fields_ok and any(
            word in clarification.casefold()
            for word in ("amount", "much", "cost", "price")
        )
    elif clarification:
        fields_ok = False
    failures = []
    if not route_ok:
        failures.append(f"tool expected {case['operation']!r}, got {operation!r}")
    if not fields_ok:
        failures.append(
            f"arguments expected {case['arguments']!r}, got {arguments!r}; clarification={clarification!r}"
        )
    failures.extend(inventions)
    return True, route_ok, fields_ok, inventions, failures


async def run(
    service_type: type,
    candidate: type | None = None,
    prompt: str = "archived",
    show_raw: bool = False,
    schema_mode: str = "archived",
) -> int:
    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            tags = await client.get(f"{OLLAMA}/api/tags")
            tags.raise_for_status()
            available = {item["name"]: item for item in tags.json()["models"]}
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            print(f"Cannot verify installed Ollama models: {error}", flush=True)
            return 1
        missing = [name for name in MODELS if name not in available]
        if missing:
            print(
                f"Missing installed models; no inference calls made: {missing}",
                flush=True,
            )
            return 1
        print(
            f"Pinned A.2 {REVISION}; fixed date {TODAY}; schema/tool/fields scored before dispatch. Tool score uses the raw JSON operation even when schema validation fails.",
            flush=True,
        )
        print(
            "Rubric: null/empty omitted; exact non-null keys, no invented fields; names case-insensitive with listed aliases; amounts compared as decimal values; draft_action required; followup accepts a patch or complete consistent draft; clarification must be appropriate.",
            flush=True,
        )
        for model in MODELS:
            print(
                f"\nMODEL {model} digest={available[model].get('digest', 'unknown')}",
                flush=True,
            )
            totals = {"schema": 0, "tool": 0, "fields": 0, "exact": 0}
            groups: dict[str, list[int]] = {}
            elapsed_total = 0.0
            invention_count = 0
            for number, case in enumerate(CASES, 1):
                spy = await prompt_for(service_type, case)
                assert spy.schema is not None
                if prompt == "missing-amount":
                    spy.messages[0]["content"] += " " + MISSING_AMOUNT_PROMPT
                schema = candidate or spy.schema
                start = time.perf_counter()
                raw = ""
                try:
                    response = await client.post(
                        f"{OLLAMA}/api/chat",
                        json={
                            "model": model,
                            "messages": spy.messages,
                            "stream": False,
                            "format": wire_schema(schema, schema_mode),
                            "options": {"temperature": 0},
                        },
                    )
                    raw = response.text
                    if candidate is not None and union_rejected(response):
                        print(
                            f"Ollama rejected the discriminated schema for {model} at {case['id']}: {raw}",
                            flush=True,
                        )
                        return 1
                    response.raise_for_status()
                    raw = response.json()["message"]["content"]
                    if not isinstance(raw, str):
                        raise TypeError("Model content is not a string")
                    valid, tool, fields, inventions, failures = score(case, raw, schema)
                except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
                    valid, tool, fields, inventions, failures = (
                        False,
                        False,
                        False,
                        [],
                        [f"request/response: {error}"],
                    )
                duration = time.perf_counter() - start
                elapsed_total += duration
                invention_count += len(inventions)
                exact = valid and tool and fields
                for key, value in (
                    ("schema", valid),
                    ("tool", tool),
                    ("fields", fields),
                    ("exact", exact),
                ):
                    totals[key] += int(value)
                group = groups.setdefault(case["group"], [0, 0])
                group[0] += int(exact)
                group[1] += 1
                print(
                    f"  {number:02}/{len(CASES)} {case['id']}: schema={int(valid)} tool={int(tool)} fields={int(fields)} exact={int(exact)} {duration:.2f}s",
                    flush=True,
                )
                print(f"    INPUT: {case['text']}", flush=True)
                if failures:
                    for failure in failures:
                        print(f"    {failure}", flush=True)
                if failures or show_raw:
                    print(f"    RAW: {raw!r}", flush=True)
            print(
                f"  TOTAL schema={totals['schema']}/{len(CASES)} tool={totals['tool']}/{len(CASES)} fields={totals['fields']}/{len(CASES)} exact={totals['exact']}/{len(CASES)} time={elapsed_total:.2f}s",
                flush=True,
            )
            capture_passed, capture_total = groups["capture"]
            ready = (
                totals["exact"] >= 15
                and capture_passed == capture_total
                and invention_count == 0
            )
            print(
                f"  READINESS {'PASS' if ready else 'FAIL'}: exact >= 15/16; capture = 5/5; invented amounts/IDs = {invention_count} (must be 0)",
                flush=True,
            )
            print(
                "  GROUPS "
                + " ".join(
                    f"{group}={passed}/{count}"
                    for group, (passed, count) in groups.items()
                ),
                flush=True,
            )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source", type=Path, required=True, help="Extracted A.2 backend/src directory"
    )
    parser.add_argument(
        "--schema",
        choices=("archived", "discriminated", "category-enum"),
        default="archived",
    )
    parser.add_argument(
        "--prompt", choices=("archived", "missing-amount"), default="archived"
    )
    parser.add_argument("--show-raw", action="store_true")
    options = parser.parse_args()
    if options.prompt == "missing-amount" and options.schema != "discriminated":
        parser.error("--prompt missing-amount requires --schema discriminated")
    source = options.source.resolve()
    for relative, expected in SOURCE_HASHES.items():
        path = source / relative
        if (
            not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != expected
        ):
            print(
                f"Source is missing or does not match A.2 {REVISION}: {path}",
                file=sys.stderr,
            )
            return 1
    sys.path.insert(0, str(source))
    module = importlib.import_module("engram.services.conversation")
    if not Path(module.__file__).resolve().is_relative_to(source):
        raise RuntimeError("The imported service is not from the requested source")
    if not callable(getattr(module.ConversationService, "_converse_locked", None)):
        raise RuntimeError("The source lacks the expected A.2 conversation interface")
    candidate = discriminated_schema() if options.schema != "archived" else None
    if candidate is not None:
        check_candidate(candidate)
    print(f"Schema: {options.schema}", flush=True)
    print(f"Prompt: {options.prompt}", flush=True)
    return asyncio.run(
        run(
            module.ConversationService,
            candidate,
            options.prompt,
            options.show_raw,
            options.schema,
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
