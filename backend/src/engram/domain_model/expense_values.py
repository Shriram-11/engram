from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from zoneinfo import ZoneInfo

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
    investment = "investment"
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
