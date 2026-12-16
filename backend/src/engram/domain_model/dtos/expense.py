from datetime import date, datetime

from pydantic import BaseModel, field_validator

from engram.domain_model.expense_values import Category, Currency, minor_units, utc_text


class ExpenseInput(BaseModel):
    name: str
    amount: str
    category: Category
    currency: Currency = Currency.INR
    description: str = ""
    expense_date: date | datetime

    @field_validator("expense_date", mode="before")
    @classmethod
    def reject_numeric_date(cls, value):
        if not isinstance(value, (str, date)):
            raise ValueError("Date must be an ISO date or timezone-aware datetime")
        return value

    @field_validator("amount")
    @classmethod
    def valid_amount(cls, value):
        minor_units(value)
        return value

    @field_validator("expense_date")
    @classmethod
    def valid_date(cls, value):
        utc_text(value)
        return value

    @field_validator("name", "description")
    @classmethod
    def valid_text(cls, value, info):
        value = value.strip()
        limit = 100 if info.field_name == "name" else 500
        if (info.field_name == "name" and not value) or len(value) > limit:
            raise ValueError(
                f"{info.field_name} must be at most {limit} characters and name must not be blank"
            )
        return value


class ExpenseOutput(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    name: str
    amount_minor: int
    currency: Currency
    category: Category
    description: str
    expense_date: str
    legacy_category: str | None


class MonthlyTotal(BaseModel):
    month: str
    total_minor: int
    previous_total_minor: int
    delta_minor: int
    delta_percent: float | None


class CurrencyStats(BaseModel):
    total_minor: int
    count: int
    by_category: dict[Category, int]
    by_month: dict[str, int]
    min: ExpenseOutput | None
    max: ExpenseOutput | None
    average_minor: int | None
    top_category: Category | None
    monthly: list[MonthlyTotal]
    previous_total_minor: int | None = None
    delta_minor: int | None = None
    delta_percent: float | None = None


class ExpenseHistory(BaseModel):
    expenses: list[ExpenseOutput]
    by_currency: dict[Currency, CurrencyStats]


class ExpenseStats(BaseModel):
    by_currency: dict[Currency, CurrencyStats]


class MonthlyExpenseStats(ExpenseStats):
    month: str
