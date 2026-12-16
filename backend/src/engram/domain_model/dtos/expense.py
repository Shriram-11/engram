from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from zoneinfo import ZoneInfo

from pydantic import BaseModel, field_validator

LOCAL = ZoneInfo("Asia/Kolkata")


class Category(StrEnum):
    groceries = "groceries"
    dining = "dining"
    transport = "transport"
    housing = "housing"
    utilities = "utilities"
    health = "health"
    shopping = "shopping"
    entertainment = "entertainment"
    travel = "travel"
    education = "education"
    other = "other"


class Currency(StrEnum):
    INR = "INR"
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"


def minor_units(value: str, allow_zero: bool = False) -> int:
    try:
        amount = Decimal(value)
        if (
            not amount.is_finite()
            or amount < 0
            or (not allow_zero and amount == 0)
            or amount.as_tuple().exponent < -2
            or amount > Decimal("1000000000")
        ):
            raise ValueError()
        return int(amount * 100)
    except (InvalidOperation, ValueError):
        raise ValueError(
            "Amount must be positive, at most 1000000000, and have at most two decimal places"
        )


def utc_text(value: date | datetime) -> str:
    if not isinstance(value, datetime):
        value = datetime.combine(value, time.min, LOCAL)
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Datetime must include a timezone")
    try:
        converted = value.astimezone(timezone.utc)
        converted.astimezone(LOCAL)
        return converted.isoformat(timespec="microseconds").replace("+00:00", "Z")
    except (OverflowError, ValueError) as error:
        raise ValueError("Date is outside the supported range") from error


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
