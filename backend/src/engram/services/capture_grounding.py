import re
from decimal import Decimal, InvalidOperation

from engram.services.natural_dates import MATCH

_NOTE = re.compile(
    r"(?:\b(?:note|memo|description)\s*[:=-]\s*|"
    r"[.!?\n]\s*(?:note|memo|description)\s+)(.+)$",
    re.I,
)
_NUMBER = r"(?<![\w.,+#-])\d+(?:,\d{3})*(?:\.\d+)?(?!\w|\.\d|,\d)"
_CURRENCY = r"(?:[₹$€£]|\b(?:INR|USD|EUR|GBP|rupees?|dollars?|euros?|pounds?)\b)"


def split_note(text: str) -> tuple[str, str | None]:
    note = _NOTE.search(text)
    if note is None:
        return text, None
    return text[: note.start()].rstrip(" ,;"), note.group(1).strip()


def ground_amount(text: str, amount: str | None) -> str | None:
    expense_text, _ = split_note(text)
    source = MATCH.sub(" ", expense_text)
    source = re.sub(r"#\s*\d+\b", " ", source)
    if re.search(
        rf"[+-]\s*(?:{_CURRENCY}\s*)?\d|{_CURRENCY}\s*[+-]\s*\d", source, re.I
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
