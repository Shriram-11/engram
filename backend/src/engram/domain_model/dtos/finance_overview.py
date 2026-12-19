from datetime import date
from typing import Literal

from pydantic import BaseModel

from engram.domain_model.dtos.expense_filters import ExpensePeriod
from engram.domain_model.expense_values import Category, Currency

FinanceTrendGranularity = Literal["day", "week", "month", "year"]


class FinanceTrendBucket(BaseModel):
    date: date
    income_minor: int = 0
    spending_minor: int = 0
    invested_minor: int = 0


class FinanceActivity(BaseModel):
    id: int
    kind: Literal["income", "expense"]
    name: str
    category: Category | None
    amount_minor: int
    currency: Currency
    date: str


class FinanceCurrencyOverview(BaseModel):
    income_minor: int
    spending_minor: int
    invested_minor: int
    remaining_minor: int
    spending_percent: float | None
    invested_percent: float | None
    remaining_percent: float | None
    income_count: int
    expense_count: int
    by_category: dict[Category, int]
    trend: list[FinanceTrendBucket]
    recent_activity: list[FinanceActivity]


class FinanceOverview(BaseModel):
    current_period: ExpensePeriod
    granularity: FinanceTrendGranularity
    by_currency: dict[Currency, FinanceCurrencyOverview]
