from typing import Literal

from pydantic import BaseModel

from engram.domain_model.expense_values import Category, Currency


class ExpenseValues(BaseModel):
    name: str
    amount_minor: int
    currency: Currency
    category: Category
    description: str
    expense_date: str


class ExpenseQuery(BaseModel):
    start: str | None = None
    end: str | None = None
    category: Category | None = None
    currency: Currency | None = None
    name: str | None = None
    search: str | None = None
    minimum: int | None = None
    maximum: int | None = None
    order: Literal["asc", "desc"] = "desc"
