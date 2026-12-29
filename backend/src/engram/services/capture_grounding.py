import re
from datetime import date
from decimal import Decimal, InvalidOperation

from engram.domain_model.dtos.capture import ProposedExpense
from engram.services.natural_dates import MATCH, parse_day

_NOTE = re.compile(
    r"(?:\b(?:note|memo|description)\s*[:=-]\s*|"
    r"[.!?\n]\s*(?:note|memo|description)\s+)(.+)$",
    re.I | re.S,
)
_NUMBER = r"(?<![\w.,+#-])\d+(?:,\d{3})*(?:\.\d+)?(?!\w|\.\d|,\d)"
_CURRENCY = r"(?:[₹$€£]|\b(?:INR|USD|EUR|GBP|rupees?|dollars?|euros?|pounds?)\b)"


def split_note(text: str) -> tuple[str, str | None]:
    note = _NOTE.search(text)
    if note is None:
        return text, None
    return text[: note.start()].rstrip(" \t\r\n,;"), note.group(1).strip()


def ground_amount(text: str, amount: str | None) -> str | None:
    expense_text, _ = split_note(text)
    source = MATCH.sub(" ", expense_text)
    source = re.sub(r"#\s*\d+\b", " ", source)
    if re.search(
        rf"(?<!\w)[+-]\s*(?:{_CURRENCY}\s*)?\d|{_CURRENCY}\s*[+-]\s*\d|\d\s*[-–—]\s*\d",
        source,
        re.I,
    ):
        return None
    numbers = re.findall(_NUMBER, source)
    marked = re.findall(
        rf"{_CURRENCY}\s*({_NUMBER})|({_NUMBER})\s*{_CURRENCY}", source, re.I
    )
    if len(numbers) > 1 and re.search(r"\b(?:either|or)\b", source, re.I):
        return None
    candidates = [next(value for value in pair if value) for pair in marked]
    if len(candidates) != 1:
        candidates = numbers if not candidates else []
    if len(candidates) != 1 or not amount:
        return None
    if not marked and re.search(
        rf"\b(?:paid\s+for|bought|purchased)\s+{_NUMBER}\s+[a-z]+\b",
        source,
        re.I,
    ):
        return None
    parsed_amount = re.fullmatch(
        rf"\s*(?:{_CURRENCY}\s*)?(\d+(?:,\d{{3}})*(?:\.\d+)?)(?:\s*{_CURRENCY})?\s*",
        amount,
        re.I,
    )
    if not parsed_amount:
        return None
    try:
        if Decimal(parsed_amount.group(1).replace(",", "")) != Decimal(
            candidates[0].replace(",", "")
        ):
            return None
    except InvalidOperation:
        return None
    return candidates[0].replace(",", "")


def ground_currency(text: str, proposed: str | None) -> tuple[bool, str | None]:
    currencies = {
        code
        for code, pattern in {
            "INR": r"₹|\b(?:INR|rupees?)\b",
            "USD": r"\b(?:USD|dollars?)\b",
            "EUR": r"€|\b(?:EUR|euros?)\b",
            "GBP": r"£|\b(?:GBP|pounds?)\b",
        }.items()
        if re.search(pattern, text, re.I)
    }
    if "$" in text and not re.search(r"\bUSD\b", text, re.I):
        return False, None
    if len(currencies) > 1:
        return False, None
    currency = next(iter(currencies), None)
    return (not currency or proposed is None or proposed == currency), currency


def batch_parts(text: str, single_name: str | None = None) -> list[str]:
    expense_text, _ = split_note(text)
    protected = [False] * len(expense_text)
    for pattern in (MATCH, re.compile(r"\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b")):
        for match in pattern.finditer(expense_text):
            protected[match.start() : match.end()] = [True] * len(match.group())
    separators = [
        match
        for match in re.finditer(
            rf"\band\b|\bplus\b(?=\s+(?:{_CURRENCY}\s*)?\d)|"
            rf"\.(?=\s+(?:(?:{_CURRENCY}\s*)?\d|paid\b|spent\b|bought\b))|[,;\n]",
            expense_text,
            re.I,
        )
        if not any(protected[match.start() : match.end()])
    ]
    separators = [
        match
        for match in separators
        if not (
            match.group() == ","
            and (
                MATCH.fullmatch(expense_text[: match.start()].strip())
                or MATCH.fullmatch(expense_text[match.end() :].strip(" .!?"))
            )
        )
    ]
    if (
        len(separators) == 1
        and separators[0].group().casefold() == "and"
        and single_name
        and re.search(r"\band\b", single_name, re.I)
        and re.search(re.escape(single_name), expense_text, re.I)
        and not re.search(r"\d", single_name)
        and not re.search(
            r"\b(?:paid|spent|bought|purchased)\b",
            expense_text[separators[0].end() :],
            re.I,
        )
    ):
        separators = []
    parts = []
    start = 0
    for match in separators:
        parts.append(expense_text[start : match.start()].strip())
        start = match.end()
    parts.append(expense_text[start:].strip())
    return parts


def ground_batch(
    parts: list[str], rows: list[ProposedExpense], today: date
) -> list[tuple[str, date | None, str | None]] | None:
    if len(parts) < 2 or len(parts) != len(rows) or any(not part for part in parts):
        return None
    dates = [list(MATCH.finditer(part)) for part in parts]
    if any(len(matches) > 1 for matches in dates):
        return None
    shared = None
    if sum(map(len, dates)) == 1 and dates[-1]:
        match = dates[-1][0]
        if not parts[-1][match.end() :].strip(" .!? "):
            shared = match.group()

    def match_row(
        part: str, day_matches: list[re.Match[str]], row: ProposedExpense
    ) -> tuple[str, date | None, str | None] | None:
        words = re.findall(r"\w+", row.name or "")
        meaningful = [
            word
            for word in words
            if not re.fullmatch(
                r"(?:INR|USD|EUR|GBP|rupees?|dollars?|euros?|pounds?|\d+)", word, re.I
            )
        ]
        if not meaningful or not all(
            re.search(r"\b" + re.escape(word) + r"\b", part, re.I) for word in words
        ):
            return None
        amount = ground_amount(part, row.amount)
        if amount is None:
            return None
        currency_ok, currency = ground_currency(part, row.currency)
        if not currency_ok:
            return None
        expression = day_matches[0].group() if day_matches else shared
        try:
            day = parse_day(expression, today) if expression else None
            if day is not None and (
                not row.date_expression or parse_day(row.date_expression, today) != day
            ):
                return None
            if (
                day is None
                and row.date_expression
                and row.date_expression.strip().casefold() != "today"
            ):
                return None
        except (ValueError, OverflowError):
            return None
        return amount, day, currency

    result = []
    for part, day_matches, row in zip(parts, dates, rows, strict=True):
        value = match_row(part, day_matches, row)
        if value is None:
            return None
        result.append(value)
    return result
