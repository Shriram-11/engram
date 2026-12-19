from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from engram.domain_model.dtos.expense_filters import PeriodFilters
from engram.domain_model.expense_values import Currency, minor_units, utc_text


class IncomeInput(BaseModel):
    source: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    amount: str
    currency: Currency = Currency.INR
    income_date: date | datetime
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=500)
    ] = ""

    @field_validator("amount")
    @classmethod
    def valid_amount(cls, value: str) -> str:
        minor_units(value)
        return value

    @field_validator("income_date", mode="before")
    @classmethod
    def valid_date(cls, value: object) -> date | datetime:
        if isinstance(value, str):
            try:
                parsed_date = date.fromisoformat(value)
                if parsed_date.isoformat() == value:
                    value = parsed_date
                else:
                    raise ValueError()
            except ValueError:
                value = datetime.fromisoformat(value)
        if not isinstance(value, date):
            raise ValueError("Date must be an ISO date or timezone-aware datetime")
        utc_text(value)
        return value


class IncomeOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    amount_minor: int
    currency: Currency
    income_date: str
    description: str


class FinanceFilters(PeriodFilters):
    period: Literal["this_week", "last_week", "this_month", "custom", "all_time"] = (
        "this_month"
    )


class IncomeFilters(FinanceFilters):
    search: str | None = None
    order: Literal["asc", "desc"] = "desc"


class IncomeQuery(BaseModel):
    start: str | None = None
    end: str | None = None
    currency: Currency | None = None
    search: str | None = None
    order: Literal["asc", "desc"] = "desc"


class IncomeValues(BaseModel):
    source: str
    amount_minor: int
    currency: Currency
    income_date: str
    description: str


class IncomeHistory(BaseModel):
    incomes: list[IncomeOutput]
    total_count: int
