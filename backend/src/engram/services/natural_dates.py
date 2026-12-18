import re
from calendar import month_abbr, month_name
from datetime import date, timedelta

_MONTHS = {
    name.lower(): number
    for number in range(1, 13)
    for name in (month_name[number], month_abbr[number])
}
_MONTH = "(?:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + ")"
DAY_PATTERN = rf"(?:today|yesterday|\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}/\d{{1,2}}/\d{{4}}|\d{{1,2}}/\d{{1,2}}|\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH}(?:\s+\d{{4}})?|{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?[,]?(?:\s+\d{{4}})?)"
MATCH = re.compile(rf"\b{DAY_PATTERN}\b", re.I)
HINT = re.compile(
    rf"\b(?:{_MONTH}|today|yesterday|tomorrow|last|next|week|month|year|monday|tuesday|wednesday|thursday|friday|saturday|sunday|\d{{1,2}}/\d{{1,2}}|\d{{1,2}}-\d{{1,2}}-\d{{2,4}}|\d{{1,2}}(?:st|nd|rd|th))\b",
    re.I,
)


def parse_day(expression: str, today: date) -> date:
    def resolve(year: int, month: int, day: int) -> date:
        resolved = date(year, month, day)
        if resolved > today:
            raise ValueError("Future dates are not allowed")
        return resolved

    value = expression.strip().lower()
    if value == "today":
        return today
    if value == "yesterday":
        return today - timedelta(days=1)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return resolve(*map(int, value.split("-")))
    numeric = re.fullmatch(r"(\d{1,2})/(\d{1,2})", value)
    if numeric:
        first, second = map(int, numeric.groups())
        if first <= 12 and second <= 12 and first != second:
            raise ValueError("Ambiguous numeric date")
        day, month = (second, first) if second > 12 else (first, second)
        return resolve(today.year, month, day)
    numeric = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", value)
    if numeric:
        first, second, year = map(int, numeric.groups())
        if first <= 12 and second <= 12 and first != second:
            raise ValueError("Ambiguous numeric date")
        day, month = (second, first) if second > 12 else (first, second)
        return resolve(year, month, day)
    parts = re.fullmatch(
        rf"(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH})(?:\s+(\d{{4}}))?", value
    )
    if parts:
        year = int(parts[3]) if parts[3] else today.year
        return resolve(year, _MONTHS[parts[2]], int(parts[1]))
    parts = re.fullmatch(
        rf"({_MONTH})\s+(\d{{1,2}})(?:st|nd|rd|th)?[,]?(?:\s+(\d{{4}}))?", value
    )
    if parts:
        year = int(parts[3]) if parts[3] else today.year
        return resolve(year, _MONTHS[parts[1]], int(parts[2]))
    raise ValueError("Unsupported date")
