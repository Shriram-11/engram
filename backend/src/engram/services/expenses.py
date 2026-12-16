from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from engram.storage.sqlite import connect
from engram.domain_model.repositories import expense as repo
from engram.domain_model.dtos.expense import ExpenseInput, LOCAL, minor_units, utc_text


def local_month(row):
    return (
        datetime.fromisoformat(row["expense_date"].replace("Z", "+00:00"))
        .astimezone(LOCAL)
        .strftime("%Y-%m")
    )


def previous_month(month):
    year, number = map(int, month.split("-"))
    return f"{year - 1 if number == 1 else year:04d}-{12 if number == 1 else number - 1:02d}"


def average(total, count):
    return (
        int((Decimal(total) / count).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        if count
        else None
    )


def aggregate(rows):
    result = {}
    for row in rows:
        group = result.setdefault(
            row["currency"],
            {
                "total_minor": 0,
                "count": 0,
                "by_category": {},
                "by_month": {},
                "min": None,
                "max": None,
            },
        )
        amount = row["amount_minor"]
        group["total_minor"] += amount
        group["count"] += 1
        category = row["category"]
        group["by_category"][category] = group["by_category"].get(category, 0) + amount
        month = local_month(row)
        group["by_month"][month] = group["by_month"].get(month, 0) + amount
        if group["min"] is None or amount < group["min"]["amount_minor"]:
            group["min"] = row
        if group["max"] is None or amount > group["max"]["amount_minor"]:
            group["max"] = row
    for group in result.values():
        group["average_minor"] = average(group["total_minor"], group["count"])
        group["top_category"] = max(group["by_category"], key=group["by_category"].get)
        group["monthly"] = []
        for month, total in sorted(group["by_month"].items()):
            prior = group["by_month"].get(previous_month(month), 0)
            group["monthly"].append(
                {
                    "month": month,
                    "total_minor": total,
                    "previous_total_minor": prior,
                    "delta_minor": total - prior,
                    "delta_percent": float(
                        (Decimal(total - prior) * 100 / Decimal(prior)).quantize(
                            Decimal("0.01"), rounding=ROUND_HALF_UP
                        )
                    )
                    if prior
                    else None,
                }
            )
    return result


class ExpenseService:
    def __init__(self, path: Path) -> None:
        self.path = path

    def values(self, data: ExpenseInput) -> repo.ExpenseValues:
        return (
            data.name,
            minor_units(data.amount),
            data.currency.value,
            data.category.value,
            data.description,
            utc_text(data.expense_date),
        )

    def create(self, data: ExpenseInput) -> dict:
        with connect(self.path) as db:
            return repo.create(db, self.values(data))

    def get(self, identifier: int) -> dict | None:
        with connect(self.path) as db:
            return repo.one(db, identifier)

    def update(self, identifier: int, data: ExpenseInput) -> dict | None:
        with connect(self.path) as db:
            return repo.update(db, identifier, self.values(data))

    def delete(self, identifier: int) -> bool:
        with connect(self.path) as db:
            return repo.delete(db, identifier)

    def history(
        self,
        start=None,
        end=None,
        category=None,
        currency=None,
        name=None,
        min_amount=None,
        max_amount=None,
        order="desc",
    ) -> dict:
        if start and end and start > end:
            raise ValueError("Start date must precede end date")
        low = minor_units(min_amount, True) if min_amount is not None else None
        high = minor_units(max_amount, True) if max_amount is not None else None
        if low is not None and high is not None and low > high:
            raise ValueError("Minimum amount must not exceed maximum")
        if end == date.max:
            raise ValueError("End date is too large")
        with connect(self.path) as db:
            rows = repo.history(
                db,
                utc_text(start) if start else None,
                utc_text(end + timedelta(days=1)) if end else None,
                category,
                currency,
                name.strip() if name else None,
                low,
                high,
                order,
            )
        return {"expenses": rows, "by_currency": aggregate(rows)}

    def stats(self, month: str | None = None) -> dict:
        with connect(self.path) as db:
            rows = repo.history(db)
        all_stats = aggregate(rows)
        if month is None:
            return {"by_currency": all_stats}
        try:
            parsed = date.fromisoformat(month + "-01")
            if parsed.strftime("%Y-%m") != month:
                raise ValueError()
        except ValueError:
            raise ValueError("Month must be YYYY-MM")
        selected = aggregate([row for row in rows if local_month(row) == month])
        for currency, overall in all_stats.items():
            if (
                overall["by_month"].get(previous_month(month), 0)
                and currency not in selected
            ):
                selected[currency] = {
                    "total_minor": 0,
                    "count": 0,
                    "average_minor": None,
                    "min": None,
                    "max": None,
                    "by_category": {},
                    "by_month": {},
                    "monthly": [],
                    "top_category": None,
                }
        for currency, group in selected.items():
            previous = all_stats[currency]["by_month"].get(previous_month(month), 0)
            group["previous_total_minor"] = previous
            group["delta_minor"] = group["total_minor"] - previous
            group["delta_percent"] = (
                float(
                    (Decimal(group["delta_minor"]) * 100 / Decimal(previous)).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                )
                if previous
                else None
            )
        return {"month": month, "by_currency": selected}
