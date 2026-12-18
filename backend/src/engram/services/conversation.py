import re
import secrets
import time
from calendar import month_name, monthrange
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from engram.domain_model.dtos.capture import CapturePreview
from engram.domain_model.dtos.conversation import (
    CompareArgs,
    CreateArgs,
    Filters,
    MutationArgs,
    Route,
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
        entry = self.pending.pop(token, None)
        if entry is None or entry[0] <= time.monotonic():
            raise ConfirmationError("Confirmation is invalid, expired, or already used")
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

    async def converse(self, text: str) -> dict:
        current_day = self.clock()
        today = current_day.isoformat()
        prompt = (
            "Classify the user's request for an expense tracker. "
            "Choose list for showing records, total for spending totals, compare for two periods, "
            "create for recording new expenses, edit for changing a record, delete for removing one. "
            "Choose unsupported for unrelated tasks and clarify for unclear or mixed operations. "
            "Examples: 'what did I spend on yesterday' => list; 'what did I spent on' => list; 'how much did I spend' => total; "
            "'spent 250 INR on groceries yesterday' => create; 'delete expense 1' => delete; 'write a poem' => unsupported. Request: "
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
                "edit": "Extract the explicit expense identifier or filters.name, and patch containing only requested changes. Amount must be a decimal string.",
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
            preview: CapturePreview = await self.capture.preview(text)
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
        result = await self.registry.dispatch(route.operation, arguments)
        if route.operation in {"edit", "delete"}:
            return {"tool": route.operation, "arguments": arguments, **result}
        return {
            "status": "completed",
            "tool": route.operation,
            "arguments": arguments,
            "data": result,
        }
