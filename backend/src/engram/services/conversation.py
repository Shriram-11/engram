import asyncio
import re
import secrets
import time
from calendar import month_name, monthrange
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from engram.domain_model.dtos.capture import Extraction, ProposedExpense
from engram.domain_model.dtos.conversation import (
    CompareArgs,
    CreateArgs,
    ExpensePatch,
    Filters,
    MutationArgs,
    Route,
    TargetArgs,
)
from engram.domain_model.dtos.expense import ExpenseInput, ExpenseOutput
from engram.domain_model.errors import ConfirmationError, ToolDispatchError
from engram.domain_model.expense_values import LOCAL, Category
from engram.services.capture import CaptureService
from engram.services.expenses import ExpenseService
from engram.services.natural_dates import DAY_PATTERN, HINT, MATCH, parse_day
from engram.services.ollama import OllamaClient
from engram.services.tools import ToolRegistry

_DATE = r"\d{4}-\d{2}-\d{2}"
_DAY = DAY_PATTERN
_DATE_ONLY_QUERY = re.compile(
    rf"\s*(?:(?:list|show) (?:all )?expenses|(?:total|sum) (?:all )?expenses|how much did i spend)"
    rf"(?:\s+(?:on\s+)?{_DAY}|\s+from\s+{_DAY}\s+(?:to|through)\s+{_DAY})?[.!?]*\s*",
    re.I,
)
_TEMPORAL_HINT = re.compile(
    r"\b(?:today|yesterday|tomorrow|week|weeks|weekend|month|months|year|years|"
    r"last|past|next|since|before|after|between|during|from|until|through|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"january|february|march|april|may|june|july|august|september|october|november|december|"
    r"\d{4}|\d{1,2}[/.-]\d{1,2})\b",
    re.I,
)


_PLAIN_DATED_READ = re.compile(
    rf"(?P<question>what did i (?:spend|spent) on|what (?:expenses|did i (?:buy|purchase))|how much did i (?:spend|spent))\s+(?:on\s+)*{_DAY}",
    re.I,
)


def _plain_dated_read(text: str) -> str | None:
    normalized = re.sub(r"[,?!]+", " ", text)
    normalized = " ".join(normalized.split())
    match = _PLAIN_DATED_READ.fullmatch(normalized)
    if not match:
        return None
    return "total" if match.group("question").lower().startswith("how much") else "list"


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


@dataclass
class PendingSelection:
    operation: Literal["edit", "delete"]
    candidates: dict[int, ExpenseOutput]
    patch: ExpensePatch | None = None


@dataclass
class ConversationState:
    expires: float
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    draft: ProposedExpense | None = None
    source: str = ""
    expected: str | None = None
    token: str | None = None
    tool: str | None = None
    read_filters: dict[str, str] | None = None
    read_text: str | None = None
    read_operation: str | None = None
    selection: PendingSelection | None = None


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
        self.conversations: dict[str, ConversationState] = {}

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
        changes: dict[str, Any] = {}
        if operation == "edit":
            if not isinstance(args, MutationArgs) or args.patch is None:
                raise ToolDispatchError("Provide at least one change")
            changes = args.patch.model_dump(exclude_none=True)
            if not changes:
                raise ToolDispatchError("Provide at least one change")
            try:
                ExpenseInput.model_validate(
                    {
                        "name": "placeholder",
                        "amount": "1",
                        "category": "other",
                        "expense_date": self.clock(),
                        **changes,
                    }
                )
            except ValueError as error:
                raise ToolDispatchError("Invalid expense change") from error
        targets = await self._target(args)
        if len(targets) != 1:
            return {
                "status": "clarification",
                "message": (
                    f"Reply with a displayed expense ID, for example #{targets[0].id}."
                    if targets
                    else "No matching expense found. Please identify the expense."
                ),
                "candidates": [item.model_dump(mode="json") for item in targets[:100]],
            }
        before = targets[0]
        replacement = None
        if operation == "edit":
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
            values.update(changes)
            try:
                replacement = ExpenseInput.model_validate(values)
            except ValueError as error:
                raise ToolDispatchError("Invalid expense change") from error
            replacement.amount = f"{Decimal(replacement.amount):.2f}"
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
            (state for state in self.conversations.values() if state.token == token),
            None,
        )
        if state is not None:
            async with state.lock:
                return await self._confirm(token, cancel, state)
        return await self._confirm(token, cancel, None)

    async def _confirm(
        self, token: str, cancel: bool, state: ConversationState | None
    ) -> dict:
        entry = self.pending.pop(token, None)
        now = time.monotonic()
        if (
            entry is None
            or entry[0] <= now
            or (state is not None and state.expires <= now)
        ):
            raise ConfirmationError("Confirmation is invalid, expired, or already used")
        if state is not None:
            state.token = None
            state.tool = None
            state.draft = None
            state.expected = None
            state.source = ""
            state.selection = None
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

    def _state(self, conversation_id: str | None) -> tuple[str, ConversationState]:
        now = time.monotonic()
        for key, value in list(self.conversations.items()):
            if value.expires <= now and not value.lock.locked():
                self.pending.pop(value.token, None)
                del self.conversations[key]
        state = self.conversations.get(conversation_id or "")
        if state is None:
            if len(self.conversations) >= 256:
                key = next(
                    (
                        key
                        for key, value in self.conversations.items()
                        if not value.lock.locked()
                    ),
                    None,
                )
                if key is None:
                    raise ToolDispatchError("Too many active conversations")
                evicted = self.conversations.pop(key)
                self.pending.pop(evicted.token, None)
            conversation_id = secrets.token_urlsafe(32)
            state = ConversationState(expires=now + 300)
            self.conversations[conversation_id] = state
        state.expires = now + 300
        return conversation_id, state

    async def converse(self, text: str, conversation_id: str | None = None) -> dict:
        conversation_id, state = self._state(conversation_id)
        async with state.lock:
            result = await self._converse(text, state)
            if result.get("status") == "confirmation":
                if state.token and state.token != result["token"]:
                    self.pending.pop(state.token, None)
                state.token = result["token"]
                state.tool = result.get("tool")
                if state.tool != "create":
                    state.draft = None
                    state.expected = None
                    state.source = ""
            result["conversation_id"] = conversation_id
            if state.token and result.get("token") != state.token:
                if (
                    state.token in self.pending
                    and self.pending[state.token][0] > time.monotonic()
                ):
                    result["active_confirmation"] = {
                        "token": state.token,
                        "tool": state.tool,
                    }
                else:
                    state.token = None
                    state.tool = None
            return result

    def _preview_draft(self, state: ConversationState) -> dict:
        assert state.draft is not None
        for field_name in ("name", "amount"):
            if not getattr(state.draft, field_name):
                state.expected = field_name
                question = {
                    "name": "What was the expense for?",
                    "amount": "How much was it?",
                }[field_name]
                return {
                    "status": "clarification",
                    "tool": "create",
                    "message": question,
                }
        state.expected = None
        if not state.draft.category:
            state.draft.category = Category.other.value
        preview = self.capture.validate_extraction(
            state.source, Extraction(records=[state.draft], clarification=None)
        )
        if preview.status != "ready":
            if preview.clarification and "date" in preview.clarification.lower():
                state.expected = "date"
            return {
                "status": "clarification",
                "tool": "create",
                "message": preview.clarification,
            }
        arguments = {
            "records": [record.model_dump(mode="json") for record in preview.records]
        }
        return {
            "status": "confirmation",
            "tool": "create",
            "arguments": arguments,
            "defaults": preview.defaults,
            "token": self._token("create", arguments),
        }

    def _draft_reply(self, text: str, state: ConversationState) -> dict | None:
        if state.draft is None:
            return None
        amount = re.fullmatch(
            r"\s*(?:(?:actually|sorry)[, ]+)?(?:(?:it was|it is|it’s|it's|its|i paid|make that)\s+)?(?:[\u20b9]|INR\s*)?(\d+(?:,\d{3})*(?:\.\d{1,2})?)\s*(?:INR|rupees?)?[.!]?\s*",
            text,
            re.I,
        )
        if amount and (
            state.expected == "amount" or (state.token and state.tool == "create")
        ):
            if state.token:
                self.pending.pop(state.token, None)
                state.token = None
            state.draft.amount = amount.group(1).replace(",", "")
            if "₹" in text or re.search(r"\b(?:INR|rupees?)\b", text, re.I):
                state.draft.currency = "INR"
            if state.draft.currency == "INR" and "INR" not in state.source:
                state.source += " INR"
            return self._preview_draft(state)
        if state.expected == "date":
            date_reply = re.fullmatch(
                r"\s*(?:(?:i mean|actually|sorry)[, ]+)?(" + DAY_PATTERN + r")[.!]?\s*",
                text,
                re.I,
            )
            if date_reply:
                state.draft.date_expression = date_reply.group(1)
                state.source = (
                    HINT.sub("", MATCH.sub("", state.source))
                    + " "
                    + date_reply.group(1)
                )
                return self._preview_draft(state)
        if (
            state.expected == "name"
            and re.fullmatch(r"[\w][\w -]{0,98}[.!]?", text.strip(), re.UNICODE)
            and not re.search(
                r"\b(?:list|show|delete|remove|edit|change|update|total|compare|expense|expenses|write|tell|find|what|how|when|why)\b",
                text,
                re.I,
            )
        ):
            state.draft.name = text.strip().rstrip(".!")
            return self._preview_draft(state)
        return None

    def _retire_mutation(self, state: ConversationState) -> None:
        if state.token:
            self.pending.pop(state.token, None)
        state.token = None
        state.tool = None
        state.selection = None
        state.draft = None
        state.expected = None
        state.source = ""

    async def _select_candidate(
        self, identifier: int, state: ConversationState
    ) -> dict:
        selection = state.selection
        if selection is None:
            return {
                "status": "clarification",
                "message": "Request a new edit or delete preview first.",
            }
        if identifier not in selection.candidates:
            return {
                "status": "clarification",
                "message": "Choose an expense ID from the current candidates.",
            }
        arguments: dict[str, Any] = {"identifier": identifier}
        if selection.patch is not None:
            arguments["patch"] = selection.patch.model_dump(
                mode="json", exclude_none=True
            )
        result = await self.registry.dispatch(selection.operation, arguments)
        if result["status"] != "confirmation":
            state.selection = None
            return {
                "status": "clarification",
                "tool": selection.operation,
                "message": "That expense is no longer available. Request a new preview.",
            }
        if result["before"] != selection.candidates[identifier].model_dump(mode="json"):
            self.pending.pop(result["token"], None)
            state.selection = None
            return {
                "status": "clarification",
                "tool": selection.operation,
                "message": "That expense changed. Request a new preview.",
            }
        state.selection = None
        return {"tool": selection.operation, "arguments": arguments, **result}

    async def _converse(self, text: str, state: ConversationState) -> dict:
        identifier = re.fullmatch(r"\s*#(\d+)\s*", text)
        if identifier:
            digits = identifier.group(1).lstrip("0")
            if len(digits) > 19:
                return {
                    "status": "clarification",
                    "message": "Choose an expense ID from the current candidates.",
                }
            return await self._select_candidate(int(digits or "0"), state)
        reply = self._draft_reply(text, state)
        if reply is not None:
            return reply
        refinement = re.fullmatch(
            r"\s*(?:just|only|what about|how about)\s+(\w+)[?!.]?\s*", text, re.I
        )
        if refinement and state.read_filters is not None and state.read_operation:
            try:
                category = Category(refinement.group(1).lower())
            except ValueError:
                pass
            else:
                arguments = {**state.read_filters, "category": category.value}
                result = await self.registry.dispatch(state.read_operation, arguments)
                state.read_filters = arguments
                state.read_text = text
                return {
                    "status": "completed",
                    "tool": state.read_operation,
                    "arguments": arguments,
                    "data": result,
                }
        current_day = self.clock()
        followup = bool(
            state.read_filters is not None
            and re.match(r"\s*(?:and|what about|how about|only|just)\b", text, re.I)
        )
        today = current_day.isoformat()
        prompt = (
            "Classify the user's request for an expense tracker. "
            "Choose list for showing records, total for spending totals, compare for two periods, "
            "create for recording new expenses, edit for changing a record, delete for removing one. "
            "Choose unsupported for unrelated tasks and clarify for unclear or mixed operations. "
            "Short reports of a purchase are create even without 'spent' or an amount. "
            "Examples: 'what did I spend on yesterday' => list; 'what did I spent on' => list; 'how much did I spend' => total; "
            "'90 for parking today' => create; 'paid for lunch' => create; 'spent 250 INR on groceries yesterday' => create; 'delete expense 1' => delete; 'write a poem' => unsupported. Request: "
            + (
                ("Previous query: " + state.read_text + ". Follow-up: ")
                if followup and state.read_text
                else ""
            )
            + text
        )
        direct_read = _plain_dated_read(text)
        route = (
            Route(operation=direct_read)
            if direct_read
            else await self.model.generate(prompt, Route)
        )
        if route.operation in {"clarify", "unsupported"}:
            return {
                "status": "clarification",
                "tool": route.operation,
                "message": route.clarification or "Please clarify your request.",
            }
        if route.operation in {"create", "edit", "delete"}:
            self._retire_mutation(state)
        arguments = {}
        if route.operation != "create" and not direct_read:
            schemas = {
                "list": Filters,
                "total": Filters,
                "compare": CompareArgs,
                "edit": MutationArgs,
                "delete": TargetArgs,
            }
            schema = schemas[route.operation]
            instructions = {
                "list": "Extract only explicitly requested filters. Omit unspecified dates, category, currency and name.",
                "total": "Extract only explicitly requested filters. Omit unspecified dates, category, currency and name.",
                "compare": "Extract first_month and second_month as YYYY-MM. Example November 2026 and December 2026 => 2026-11 and 2026-12.",
                "edit": 'Extract the expense name or ID and only requested changes. Amount is the exact number as a decimal string. Do not include the word expense in the name. Example: change the taxi expense amount to 90 INR -> {"filters":{"name":"taxi"},"patch":{"amount":"90"}}.',
                "delete": "Extract the explicit expense identifier or filters.name. Never invent an identifier.",
            }
            arguments_model = await self.model.generate(
                f"Today is {today} in Asia/Kolkata. {instructions[route.operation]} Request: {text}",
                schema,
            )
            arguments = arguments_model.model_dump(
                mode="json", exclude_none=True, exclude_unset=True
            )
        explicit_ids = re.findall(r"\b(?:id|expense)\s*#?\s*(\d+)\b", text, re.I)
        if route.operation in {"edit", "delete"} and (
            len(explicit_ids) > 1
            or (explicit_ids and re.search(r"\b(?:and|or)\s*#?\s*\d+\b", text, re.I))
        ):
            return {
                "status": "clarification",
                "tool": route.operation,
                "message": "Please request one record at a time.",
            }
        if route.operation in {"edit", "delete"} and explicit_ids:
            arguments["identifier"] = int(explicit_ids[0])
            arguments.pop("filters", None)
        filters = arguments.get("filters", arguments)
        if isinstance(filters, dict):
            for key in ("name", "category", "currency"):
                value = filters.get(key)
                if isinstance(value, str) and value.casefold() not in text.casefold():
                    generic = _DATE_ONLY_QUERY.fullmatch(text)
                    if generic and route.operation in {"list", "total"}:
                        filters.pop(key)
                    else:
                        return {
                            "status": "clarification",
                            "tool": route.operation,
                            "message": f"Please clarify the {key} filter.",
                        }
        if (
            route.operation in {"edit", "delete"}
            and arguments.get("identifier") is not None
        ):
            identifier = str(arguments["identifier"])
            if not re.search(
                r"\b(?:id|expense)\s*#?\s*" + re.escape(identifier) + r"(?!\d)",
                text,
                re.I,
            ):
                return {
                    "status": "clarification",
                    "tool": route.operation,
                    "message": "Please provide the expense ID explicitly.",
                }
        filters = arguments.get("filters", arguments)
        if route.operation in {"list", "total"} and not _ground_read_dates(
            text, filters, current_day
        ):
            return {
                "status": "clarification",
                "tool": route.operation,
                "message": "Please provide a complete date, such as 15 December 2026, or a date range.",
            }
        if route.operation in {"list", "total"} and followup:
            for key in ("start", "end", "category", "currency", "name"):
                if key in {"start", "end"} and MATCH.search(text):
                    continue
                if (
                    state.read_filters
                    and key in state.read_filters
                    and key not in filters
                ):
                    filters[key] = state.read_filters[key]
        if route.operation == "compare":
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
        if route.operation == "create":
            extracted = await self.capture.extract(text, conversation=True)
            for record in extracted.records:
                for field_name in ("amount", "category", "currency", "date_expression"):
                    value = getattr(record, field_name)
                    if value and value.strip().casefold() == "null":
                        setattr(record, field_name, None)
            note = re.search(
                r"(?:\b(?:note|memo|description)\s*[:=-]\s*|"
                r"[.!?\n]\s*(?:note|memo|description)\s+)(.+)$",
                text,
                re.I,
            )
            expense_text = text[: note.start()].rstrip(" ,;") if note else text
            if state.token:
                self.pending.pop(state.token, None)
                state.token = None
            state.draft = None
            state.expected = None
            if len(extracted.records) != 1:
                for record in extracted.records:
                    record.description = None
                preview = self.capture.validate_extraction(expense_text, extracted)
                if preview.status != "ready":
                    return {
                        "status": "clarification",
                        "tool": "create",
                        "message": preview.clarification,
                    }
                arguments = {
                    "records": [
                        record.model_dump(mode="json") for record in preview.records
                    ]
                }
                return {
                    "status": "confirmation",
                    "tool": "create",
                    "arguments": arguments,
                    "defaults": preview.defaults,
                    "token": self._token("create", arguments),
                }
            row = extracted.records[0]
            if row.name and not any(
                len(word) > 2
                and re.search(r"\b" + re.escape(word) + r"\b", expense_text, re.I)
                for word in re.findall(r"[\w]+", row.name)
            ):
                row.name = None
            row.description = note.group(1).strip() if note else None
            number_pattern = r"(?<![\w.+-])\d+(?:,\d{3})*(?:\.\d+)?(?!\w|\.\d)"
            undated = MATCH.sub("", expense_text)
            numbers = re.findall(number_pattern, undated)
            marked = re.findall(
                r"(?<![+\-])(?:[\u20b9$\u20ac\u00a3]|\b(?:INR|USD|EUR|GBP)\s*)\s*("
                + number_pattern
                + r")|("
                + number_pattern
                + r")\s*(?:INR|USD|EUR|GBP|rupees?)\b",
                undated,
                re.I,
            )
            amount = row.amount
            alternatives = len(numbers) > 1 and re.search(
                r"\b(?:either|or)\b", undated, re.I
            )
            if len(marked) == 1 and not alternatives:
                amount = next(value for value in marked[0] if value)
                numbers = [amount]
            try:
                amount_matches = bool(
                    amount
                    and len(numbers) == 1
                    and Decimal(amount.replace(",", ""))
                    == Decimal(numbers[0].replace(",", ""))
                )
            except InvalidOperation:
                amount_matches = False
            if amount_matches and amount:
                row.amount = amount.replace(",", "")
            else:
                row.amount = None
            if len(numbers) > 1:
                expense_text = (
                    re.sub(
                        number_pattern,
                        "",
                        MATCH.sub(lambda m: " " * len(m.group()), expense_text),
                    )
                    + " "
                    + " ".join(m.group() for m in MATCH.finditer(expense_text))
                )
            state.draft = row
            state.source = expense_text
            return self._preview_draft(state)
        result = await self.registry.dispatch(route.operation, arguments)
        if route.operation in {"edit", "delete"}:
            if (
                result["status"] == "clarification"
                and len(result.get("candidates", [])) > 1
            ):
                parsed = (
                    MutationArgs.model_validate(arguments)
                    if route.operation == "edit"
                    else TargetArgs.model_validate(arguments)
                )
                state.selection = PendingSelection(
                    operation=route.operation,
                    candidates={
                        item["id"]: ExpenseOutput.model_validate(item)
                        for item in result["candidates"]
                    },
                    patch=parsed.patch if isinstance(parsed, MutationArgs) else None,
                )
            return {"tool": route.operation, "arguments": arguments, **result}
        if route.operation in {"list", "total"}:
            state.read_filters = dict(arguments)
            state.read_text = text
            state.read_operation = route.operation
        return {
            "status": "completed",
            "tool": route.operation,
            "arguments": arguments,
            "data": result,
        }
