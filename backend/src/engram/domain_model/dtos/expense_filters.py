from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from engram.domain_model.dtos.expense_query import ExpenseQuery
from engram.domain_model.expense_values import Category, Currency


class PeriodFilters(BaseModel):
    period: Literal["this_week", "last_week", "this_month", "custom", "all_time"] = (
        "this_week"
    )
    start: date | None = None
    end: date | None = None
    currency: Currency | None = None

    @field_validator("start", "end", mode="before")
    @classmethod
    def require_iso_date(cls, value: object) -> date | None:
        if value is None or (
            isinstance(value, date) and not isinstance(value, datetime)
        ):
            return value
        if isinstance(value, str):
            parsed = date.fromisoformat(value)
            if parsed.isoformat() == value:
                return parsed
        raise ValueError("Date must be YYYY-MM-DD")


class ExpenseFilters(PeriodFilters):
    category: Category | None = None
    min_amount: str | None = None
    max_amount: str | None = None
    search: str | None = None


class ExpensePeriod(BaseModel):
    start: date | None = None
    end: date | None = None


class ResolvedExpenseFilters(BaseModel):
    model_config = ConfigDict(frozen=True)

    current_period: ExpensePeriod
    comparison_period: ExpensePeriod | None
    current_query: ExpenseQuery
    comparison_query: ExpenseQuery | None
