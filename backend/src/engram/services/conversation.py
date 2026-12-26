import asyncio
import json
import re
import secrets
import time
from calendar import month_name, monthrange
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from pydantic import ValidationError

from engram.domain_model.dtos.capture import Extraction, ProposedExpense
from engram.domain_model.dtos.conversation import (
    CompareArgs,
    CreateArgs,
    Decision,
    Filters,
    MutationArgs,
    TargetArgs,
)
from engram.domain_model.dtos.expense import ExpenseInput, ExpenseOutput
from engram.domain_model.errors import ConfirmationError, ToolDispatchError
from engram.domain_model.expense_values import LOCAL
from engram.services.capture import CaptureService
from engram.services.expenses import ExpenseService
from engram.services.natural_dates import DAY_PATTERN, HINT, MATCH, parse_day
from engram.services.ollama import OllamaClient
from engram.services.tools import ToolRegistry

_DATE = r"\d{4}-\d{2}-\d{2}"
_DAY = DAY_PATTERN
_TEMPORAL_HINT = re.compile(
    r"\b(?:today|yesterday|tomorrow|week|weeks|weekend|month|months|year|years|"
    r"last|past|next|since|before|after|between|during|from|until|through|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"january|february|march|april|may|june|july|august|september|october|november|december|"
    r"\d{4}|\d{1,2}[/.-]\d{1,2})\b",
    re.I,
)


def _ground_read_dates(text: str, filters: dict, today: date) -> bool:
    """Resolve supported explicit days without trusting model date arithmetic."""
    matches = list(MATCH.finditer(text))
    if not matches:
        if _TEMPORAL_HINT.search(text) or HINT.search(text):
            return False
        if re.search(r"\bon\b", text, re.I) and not filters.get("category"):
            return False
        filters.pop("start", None)
        filters.pop("end", None)
        return True
    if len(matches) > 2:
        return False
    remainder = MATCH.sub("", text)
    remainder = re.sub(r"\b(?:on|from|through)\b", "", remainder, flags=re.I)
    if _TEMPORAL_HINT.search(remainder) or HINT.search(remainder):
        return False
    try:
        days = [parse_day(match.group(), today) for match in matches]
        if len(days) == 1:
            if re.search(r"\b(?:from|since|before|after|until|through)\b", text, re.I):
                return False
            days.append(days[0])
        elif not re.search(rf"\bfrom\s+{_DAY}\s+(?:to|through)\s+{_DAY}\b", text, re.I):
            return False
        if days[0] > days[1] or days[1] == date.max:
            return False
    except (ValueError, OverflowError):
        return False
    filters["start"], filters["end"] = (day.isoformat() for day in days)
    return True


class ConversationService:
    def __init__(
        self,
        expenses: ExpenseService,
        capture: CaptureService,
        model: OllamaClient,
        clock: Callable[[], date] | None = None,
    ) -> None:
        self.expenses = expenses
        self.capture = capture
        self.model = model
        self.clock = clock or (lambda: datetime.now(LOCAL).date())
        self.registry = ToolRegistry()
        self.registry.register("create", CreateArgs, self._create)
        self.registry.register("list", Filters, self._list)
        self.registry.register("total", Filters, self._total)
        self.registry.register("compare", CompareArgs, self._compare)
        self.registry.register("edit", MutationArgs, self._edit)
        self.registry.register("delete", TargetArgs, self._delete)
        self.pending: dict[str, tuple[float, str, Any]] = {}
        self.conversations: dict[str, dict[str, Any]] = {}

    async def _create(self, args: CreateArgs) -> list[ExpenseOutput]:
        return await self.expenses.create_many(args.records)

    async def _list(self, args: Filters) -> dict:
        history = await self.expenses.history(**args.model_dump())
        return history.model_dump(mode="json")

    async def _total(self, args: Filters) -> dict:
        history = await self.expenses.history(**args.model_dump())
        return {
            currency.value: {"total_minor": group.total_minor, "count": group.count}
            for currency, group in history.by_currency.items()
        }

    async def _compare(self, args: CompareArgs) -> dict:
        values = []
        for month in [args.first_month, args.second_month]:
            year, number = map(int, month.split("-"))

            filters = Filters(
                start=date(year, number, 1),
                end=date(year, number, monthrange(year, number)[1]),
                category=args.category,
                currency=args.currency,
            )
            values.append(await self._total(filters))
        currencies = set(values[0]) | set(values[1])
        return {
            currency: {
                "first_minor": values[0].get(currency, {}).get("total_minor", 0),
                "second_minor": values[1].get(currency, {}).get("total_minor", 0),
                "delta_minor": values[1].get(currency, {}).get("total_minor", 0)
                - values[0].get(currency, {}).get("total_minor", 0),
            }
            for currency in sorted(currencies)
        }

    def _token(self, operation: str, payload: Any) -> str:
        now = time.monotonic()
        self.pending = {
            key: value for key, value in self.pending.items() if value[0] > now
        }
        if len(self.pending) >= 256:
            self.pending.pop(next(iter(self.pending)))
        token = secrets.token_urlsafe(32)
        self.pending[token] = (now + 300, operation, payload)
        return token

    async def _target(self, args: TargetArgs) -> list[ExpenseOutput]:
        if args.identifier is not None:
            if args.filters.model_dump(exclude_none=True):
                raise ToolDispatchError("Use either an ID or filters, not both")
            item = await self.expenses.get(args.identifier)
            return [item] if item else []
        filters = args.filters.model_dump(exclude_none=True)
        if not filters or ("name" in filters and not filters["name"].strip()):
            raise ToolDispatchError("Provide an expense ID or identifying filters")
        return (await self.expenses.history(**filters)).expenses

    async def _mutation(self, args: TargetArgs, operation: str) -> dict:
        if operation == "delete" and getattr(args, "patch", None) is not None:
            raise ToolDispatchError("Delete does not accept changes")
        targets = await self._target(args)
        if len(targets) != 1:
            return {
                "status": "clarification",
                "message": "Provide a unique expense ID.",
                "candidates": [item.model_dump(mode="json") for item in targets],
            }
        before = targets[0]
        replacement = None
        if operation == "edit":
            if (
                not isinstance(args, MutationArgs)
                or args.patch is None
                or not args.patch.model_dump(exclude_none=True)
            ):
                raise ToolDispatchError("Provide at least one change")
            values = {
                "name": before.name,
                "amount": str(before.amount_minor // 100)
                + "."
                + f"{before.amount_minor % 100:02d}",
                "currency": before.currency,
                "category": before.category,
                "description": before.description,
                "expense_date": before.expense_date,
            }
            values.update(args.patch.model_dump(exclude_none=True))
            try:
                replacement = ExpenseInput.model_validate(values)
            except ValueError as error:
                raise ToolDispatchError("Invalid expense change") from error
        token = self._token(operation, (before, replacement))
        return {
            "status": "confirmation",
            "token": token,
            "before": before.model_dump(mode="json"),
            "after": replacement.model_dump(mode="json") if replacement else None,
        }

    async def _edit(self, args: MutationArgs) -> dict:
        return await self._mutation(args, "edit")

    async def _delete(self, args: TargetArgs) -> dict:
        return await self._mutation(args, "delete")

    async def confirm(self, token: str, cancel: bool = False) -> dict:
        state = next(
            (v for v in self.conversations.values() if v.get("token") == token), None
        )
        if state is not None:
            async with state["lock"]:
                return await self._confirm(token, cancel)
        return await self._confirm(token, cancel)

    async def _confirm(self, token: str, cancel: bool) -> dict:
        entry = self.pending.pop(token, None)
        if entry is None or entry[0] <= time.monotonic():
            raise ConfirmationError("Confirmation is invalid, expired, or already used")
        for state in self.conversations.values():
            if state.get("token") == token:
                state.pop("token", None)
                state.pop("draft", None)
                state.pop("source", None)
        if cancel:
            return {"status": "cancelled"}
        _, operation, payload = entry
        if operation == "create":
            result = await self.registry.dispatch("create", payload)
            return {
                "status": "completed",
                "tool": operation,
                "data": [item.model_dump(mode="json") for item in result],
            }
        before, replacement = payload
        result = await self.expenses.mutate_if_unchanged(before, replacement)
        if result is None:
            raise ConfirmationError(
                "Expense changed or was deleted; request a new preview"
            )
        return {
            "status": "completed",
            "tool": operation,
            "data": result.model_dump(mode="json")
            if isinstance(result, ExpenseOutput)
            else {"deleted_id": before.id},
        }

    def _state(self, conversation_id: str | None) -> tuple[str, dict[str, Any]]:
        now = time.monotonic()
        expired = [
            k
            for k, v in self.conversations.items()
            if v["expires"] <= now and not v["lock"].locked()
        ]
        for key in expired:
            state = self.conversations.pop(key)
            self.pending.pop(state.get("token"), None)
        if conversation_id and conversation_id in self.conversations:
            state = self.conversations[conversation_id]
        else:
            if len(self.conversations) >= 256:
                key = next(
                    (
                        k
                        for k, v in self.conversations.items()
                        if not v["lock"].locked()
                    ),
                    None,
                )
                if key is not None:
                    state = self.conversations.pop(key)
                    self.pending.pop(state.get("token"), None)
            conversation_id = secrets.token_urlsafe(32)
            state = {"messages": [], "lock": asyncio.Lock()}
            self.conversations[conversation_id] = state
        state["expires"] = now + 300
        return conversation_id, state

    def _preview_create(
        self, arguments: dict, state: dict[str, Any], text: str
    ) -> dict:
        action = arguments.get("draft_action")
        previous = state.get("draft", [])
        if previous and action not in {"new", "update"}:
            return {
                "status": "clarification",
                "tool": "create",
                "message": "Is this a new expense or a change to the pending draft?",
            }
        if action == "new":
            previous = []
            state.pop("draft", None)
            state.pop("source", None)
        old_token = state.pop("token", None)
        if old_token:
            self.pending.pop(old_token, None)
        rows = arguments.get("records")
        if not isinstance(rows, list) or not rows or len(rows) > 20:
            return {
                "status": "clarification",
                "tool": "create",
                "message": "What expense would you like to record?",
            }
        if len(previous) > 1 and len(rows) != len(previous):
            return {
                "status": "clarification",
                "tool": "create",
                "message": "Please specify all expenses in the batch and which one to change.",
            }
        merged = []
        fields = set(ProposedExpense.model_fields)
        for index, row in enumerate(rows):
            if not isinstance(row, dict) or set(row) - fields:
                return {
                    "status": "clarification",
                    "tool": "create",
                    "message": "Please clarify the expense details.",
                }
            values = (
                dict(previous[index])
                if index < len(previous)
                else {key: None for key in fields}
            )
            values.update(
                {key: value for key, value in row.items() if value is not None}
            )
            merged.append(values)
        try:
            extracted = Extraction(
                records=[ProposedExpense.model_validate(row) for row in merged],
                clarification=None,
            )
        except ValidationError:
            return {
                "status": "clarification",
                "tool": "create",
                "message": "Please clarify the expense details.",
            }
        earlier = state.get("source", "")
        if MATCH.search(text):
            earlier = HINT.sub("", MATCH.sub("", earlier))
        if re.search(
            r"\b(?:INR|USD|EUR|GBP|rupees?|dollars?|euros?|pounds?)\b", text, re.I
        ):
            earlier = earlier.replace("$", "")
        source = earlier + "\n" + text
        state["draft"] = merged
        state["source"] = source
        for index, row in enumerate(extracted.records):
            if row.description and (
                row.description.casefold() not in source.casefold()
                or (
                    not previous
                    and row.description.strip().casefold() == text.strip().casefold()
                )
            ):
                row.description = None
                merged[index]["description"] = None
            for field in ("name", "amount", "category"):
                if not getattr(row, field):
                    return {
                        "status": "clarification",
                        "tool": "create",
                        "message": f"What is the expense {field}?",
                    }
        preview = self.capture.validate_extraction(source, extracted)
        if preview.status != "ready":
            return {
                "status": "clarification",
                "tool": "create",
                "message": preview.clarification,
            }
        args = {
            "records": [record.model_dump(mode="json") for record in preview.records]
        }
        token = self._token("create", args)
        state["token"] = token
        return {
            "status": "confirmation",
            "tool": "create",
            "arguments": args,
            "defaults": preview.defaults,
            "token": token,
        }

    async def converse(self, text: str, conversation_id: str | None = None) -> dict:
        conversation_id, state = self._state(conversation_id)
        async with state["lock"]:
            return await self._converse_locked(text, conversation_id, state)

    async def _converse_locked(
        self, text: str, conversation_id: str, state: dict[str, Any]
    ) -> dict:
        current_day = self.clock()
        system = (
            "Select an expense tracker operation and arguments. Return JSON. "
            "Operations: create, list, total, compare, edit, delete, clarify, unsupported. "
            "For create use records with name, amount (decimal string), category, currency, description, date_expression. "
            "Use description only for a separate note explicitly supplied by the user, never copy the request. "
            "Use null for unknown fields; infer a reasonable category. Set draft_action to new for a new expense or update for a correction. "
            "For list and total use optional start, end, category, currency, name. "
            "For compare use first_month and second_month (YYYY-MM), optional category and currency. "
            "For edit or delete use identifier or filters, and for edit a patch. "
            "Do not invent amounts, IDs, notes or dates. Ask one question if unclear. "
            f"Today is {current_day.isoformat()} in Asia/Kolkata."
        )
        messages = [
            {"role": "system", "content": system},
            *state["messages"],
            {"role": "user", "content": text},
        ]
        if state.get("draft"):
            messages.insert(
                1,
                {
                    "role": "system",
                    "content": "Pending expense draft: " + json.dumps(state["draft"]),
                },
            )
        decision = await self.model.chat(messages, Decision)
        operation = decision.operation
        arguments = decision.arguments.model_dump(
            mode="json", exclude_none=True, exclude_unset=True
        )
        if (
            operation in {"list", "total"}
            and state.get("last_read_dated")
            and not (MATCH.search(text) or HINT.search(text))
        ):
            result = {
                "status": "clarification",
                "tool": operation,
                "message": "Which date or date range should I use?",
            }
        elif operation in {"clarify", "unsupported"}:
            result = {
                "status": "clarification",
                "tool": operation,
                "message": decision.clarification or "Please clarify your request.",
            }
        else:
            try:
                result = await self._execute_decision(
                    operation, arguments, text, current_day, state
                )
            except (ToolDispatchError, ValidationError, TypeError, ValueError):
                result = {
                    "status": "clarification",
                    "tool": operation,
                    "message": "Please clarify the expense details.",
                }
        if operation in {"list", "total"} and result["status"] == "completed":
            state["last_read_dated"] = bool(MATCH.search(text))
        if result["status"] == "confirmation" and operation != "create":
            old = state.get("token")
            if old:
                self.pending.pop(old, None)
            state["token"] = result["token"]
            state["token_tool"] = operation
        elif result["status"] == "confirmation":
            state["token_tool"] = "create"
        state["messages"] = (
            state["messages"]
            + [
                {"role": "user", "content": text},
                {
                    "role": "assistant",
                    "content": result.get("message")
                    or (
                        "Expense preview ready."
                        if result["status"] == "confirmation"
                        else "Request completed."
                    ),
                },
            ]
        )[-12:]
        result["conversation_id"] = conversation_id
        if state.get("token") and result.get("token") != state["token"]:
            result["active_confirmation"] = {
                "token": state["token"],
                "tool": state.get("token_tool", "create"),
            }
        return result

    async def _execute_decision(
        self,
        operation: str,
        arguments: dict,
        text: str,
        current_day: date,
        state: dict[str, Any],
    ) -> dict:
        explicit_ids = re.findall(r"\b(?:id|expense)\s*#?\s*(\d+)\b", text, re.I)
        if operation in {"edit", "delete"} and (
            len(explicit_ids) > 1
            or (explicit_ids and re.search(r"\b(?:and|or)\s*#?\s*\d+\b", text, re.I))
        ):
            return {
                "status": "clarification",
                "tool": operation,
                "message": "Please request one record at a time.",
            }
        if operation in {"edit", "delete"} and explicit_ids:
            arguments["identifier"] = int(explicit_ids[0])
            arguments.pop("filters", None)
        filters = arguments.get("filters", arguments)
        if isinstance(filters, dict):
            for key in ("name", "category", "currency"):
                value = filters.get(key)
                if isinstance(value, str) and value.casefold() not in text.casefold():
                    return {
                        "status": "clarification",
                        "tool": operation,
                        "message": f"Please clarify the {key} filter.",
                    }
        if operation in {"edit", "delete"} and arguments.get("identifier") is not None:
            identifier = str(arguments["identifier"])
            if not re.search(
                r"\b(?:id|expense)\s*#?\s*" + re.escape(identifier) + r"(?!\d)",
                text,
                re.I,
            ):
                return {
                    "status": "clarification",
                    "tool": operation,
                    "message": "Please provide the expense ID explicitly.",
                }
        filters = arguments.get("filters", arguments)
        if operation in {"list", "total"} and not _ground_read_dates(
            text, filters, current_day
        ):
            return {
                "status": "clarification",
                "tool": operation,
                "message": "Please provide a complete date, such as 15 December 2026, or a date range.",
            }
        if operation == "compare":
            occurrences = [
                (match.start(), match.group())
                for match in re.finditer(r"\b\d{4}-(?:0[1-9]|1[0-2])\b", text)
            ]
            for number, name in enumerate(month_name):
                if not name:
                    continue
                for match in re.finditer(r"\b" + name + r"\s+(\d{4})\b", text, re.I):
                    occurrences.append(
                        (match.start(), f"{match.group(1)}-{number:02d}")
                    )
            months = [value for _, value in sorted(occurrences)]
            if (
                len(months) != 2
                or months[0] == months[1]
                or [arguments.get("first_month"), arguments.get("second_month")]
                != months
            ):
                return {
                    "status": "clarification",
                    "tool": "compare",
                    "message": "Please specify two distinct months and years in order.",
                }
        if operation == "create":
            return self._preview_create(arguments, state, text)
        result = await self.registry.dispatch(operation, arguments)
        if operation in {"edit", "delete"}:
            return {"tool": operation, "arguments": arguments, **result}
        return {
            "status": "completed",
            "tool": operation,
            "arguments": arguments,
            "data": result,
        }
