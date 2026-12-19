from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from engram.domain_model.dtos.expense import ExpenseOutput
from engram.domain_model.dtos.expense_filters import ExpensePeriod
from engram.domain_model.expense_values import Category, Currency

TrendGranularity = Literal["day", "month", "year"]


class ExpenseTrendBucket(BaseModel):
    model_config = ConfigDict(frozen=True)

    date: date
    total_minor: int


class DashboardCurrencyStats(BaseModel):
    model_config = ConfigDict(frozen=True)

    total_minor: int
    count: int
    average_daily_minor: int | None
    largest_expense: ExpenseOutput | None
    by_category: dict[Category, int]
    trend: list[ExpenseTrendBucket]
    previous_total_minor: int | None = None
    delta_minor: int | None = None
    delta_percent: float | None = None


class ExpenseDashboard(BaseModel):
    model_config = ConfigDict(frozen=True)

    current_period: ExpensePeriod
    comparison_period: ExpensePeriod | None
    granularity: TrendGranularity
    by_currency: dict[Currency, DashboardCurrencyStats]
