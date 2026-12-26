from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from engram.domain_model.dtos.expense import ExpenseInput
from engram.domain_model.expense_values import Category, Currency


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Filters(StrictModel):
    start: date | None = None
    end: date | None = None
    category: Category | None = None
    currency: Currency | None = None
    name: str | None = Field(default=None, min_length=1, max_length=100)


class CreateArgs(StrictModel):
    records: list[ExpenseInput] = Field(min_length=1, max_length=20)


class CompareArgs(StrictModel):
    first_month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    second_month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    category: Category | None = None
    currency: Currency | None = None

    @field_validator("first_month", "second_month")
    @classmethod
    def valid_year(cls, value: str) -> str:
        if int(value[:4]) < 2:
            raise ValueError("Year must be at least 0002")
        return value


class ExpensePatch(StrictModel):
    name: str | None = None
    amount: str | None = None
    currency: Currency | None = None
    category: Category | None = None
    description: str | None = None
    expense_date: date | None = None


class TargetArgs(StrictModel):
    identifier: int | None = Field(default=None, gt=0)
    filters: Filters = Field(default_factory=Filters)


class MutationArgs(TargetArgs):
    patch: ExpensePatch | None = None


class Route(StrictModel):
    operation: Literal[
        "list", "total", "compare", "create", "edit", "delete", "clarify", "unsupported"
    ]
    clarification: str | None = None


class DraftExpense(StrictModel):
    name: str | None = None
    amount: str | None = None
    category: str | None = None
    currency: str | None = None
    description: str | None = None
    date_expression: str | None = None


class DecisionArguments(StrictModel):
    draft_action: Literal["new", "update"] | None = None
    records: list[DraftExpense] | None = Field(default=None, max_length=20)
    start: date | None = None
    end: date | None = None
    category: Category | None = None
    currency: Currency | None = None
    name: str | None = None
    first_month: str | None = None
    second_month: str | None = None
    identifier: int | None = None
    filters: Filters | None = None
    patch: ExpensePatch | None = None


class Decision(StrictModel):
    operation: Literal[
        "list", "total", "compare", "create", "edit", "delete", "clarify", "unsupported"
    ]
    arguments: DecisionArguments = Field(default_factory=DecisionArguments)
    clarification: str | None = None


class ConversationRequest(StrictModel):
    text: str = Field(min_length=1, max_length=10000, pattern=r".*\S.*")
    conversation_id: str | None = Field(default=None, min_length=1, max_length=256)


class ConfirmationRequest(StrictModel):
    token: str = Field(min_length=1, max_length=256)
    cancel: bool = False


class ConversationResponse(StrictModel):
    conversation_id: str | None = None
    active_confirmation: dict[str, str] | None = None
    status: Literal["completed", "confirmation", "clarification", "cancelled"]
    tool: str | None = None
    arguments: dict | None = None
    data: dict | list | bool | None = None
    token: str | None = None
    message: str | None = None
    defaults: list[str] | None = None
    before: dict | None = None
    after: dict | None = None
    candidates: list[dict] | None = None
