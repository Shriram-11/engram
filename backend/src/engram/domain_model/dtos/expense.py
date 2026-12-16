from datetime import date
from decimal import Decimal, InvalidOperation
from pydantic import BaseModel, field_validator


class ExpenseInput(BaseModel):
    amount: str
    category: str
    description: str = ""
    expense_date: date

    @field_validator("amount")
    @classmethod
    def valid_amount(cls, value):
        try:
            d = Decimal(value)
            if (
                not d.is_finite()
                or d <= 0
                or d.as_tuple().exponent < -2
                or d > Decimal("1000000000")
            ):
                raise ValueError()
        except (InvalidOperation, ValueError):
            raise ValueError(
                "Amount must be positive, at most 1000000000, and have at most two decimal places"
            )
        return value

    @field_validator("category")
    @classmethod
    def valid_category(cls, value):
        value = value.strip()
        if not value or len(value) > 100:
            raise ValueError("Category is required and must be at most 100 characters")
        return value

    @field_validator("description")
    @classmethod
    def valid_description(cls, value):
        value = value.strip()
        if len(value) > 500:
            raise ValueError("Description must be at most 500 characters")
        return value
