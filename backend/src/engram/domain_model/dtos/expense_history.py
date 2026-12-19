from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from engram.domain_model.dtos.expense import ExpenseOutput
from engram.domain_model.dtos.expense_filters import ExpenseFilters
from engram.domain_model.expense_values import utc_text


class ExpenseHistoryFilters(ExpenseFilters):
    order: Literal["asc", "desc"] = "desc"
    limit: int = Field(default=50, ge=1, le=100)
    cursor: str | None = Field(default=None, min_length=1, max_length=256)


class ExpenseHistoryCursor(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    expense_date: str
    id: int = Field(ge=1, le=2**63 - 1)

    @field_validator("expense_date")
    @classmethod
    def validate_timestamp(cls, value: str) -> str:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if utc_text(parsed) != value:
            raise ValueError("Invalid cursor timestamp")
        return value


class ExpenseHistoryPage(BaseModel):
    expenses: list[ExpenseOutput]
    total_count: int
    next_cursor: str | None
