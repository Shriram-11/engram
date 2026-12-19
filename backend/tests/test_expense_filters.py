import asyncio
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from engram.domain_model.dtos.expense import ExpenseInput
from engram.domain_model.dtos.expense_filters import ExpenseFilters, ExpensePeriod
from engram.domain_model.errors import ExpenseValidationError
from engram.domain_model.expense_values import LOCAL, utc_text
from engram.domain_model.repositories.expense import ExpenseRepository
from engram.services import expense_filters
from engram.services.expense_filters import ExpenseFilterService
from engram.services.expenses import ExpenseService
from engram.storage.database import Database
from engram.storage.sqlite import migrate


@pytest.mark.parametrize(
    ("today", "filters", "current", "comparison"),
    [
        (
            date(2026, 1, 1),
            ExpenseFilters(),
            ("2025-12-29", "2026-01-01"),
            ("2025-12-22", "2025-12-25"),
        ),
        (
            date(2026, 1, 5),
            ExpenseFilters(),
            ("2026-01-05", "2026-01-05"),
            ("2025-12-29", "2025-12-29"),
        ),
        (
            date(2026, 1, 1),
            ExpenseFilters(period="last_week"),
            ("2025-12-22", "2025-12-28"),
            ("2025-12-15", "2025-12-21"),
        ),
        (
            date(2024, 3, 30),
            ExpenseFilters(period="this_month"),
            ("2024-03-01", "2024-03-30"),
            ("2024-02-01", "2024-02-29"),
        ),
        (
            date(2026, 1, 3),
            ExpenseFilters(period="this_month"),
            ("2026-01-01", "2026-01-03"),
            ("2025-12-01", "2025-12-03"),
        ),
        (
            date(2026, 1, 7),
            ExpenseFilters(
                period="custom", start=date(2025, 12, 30), end=date(2026, 1, 2)
            ),
            ("2025-12-30", "2026-01-02"),
            ("2025-12-26", "2025-12-29"),
        ),
        (
            date(2026, 1, 7),
            ExpenseFilters(
                period="custom", start=date(2026, 1, 1), end=date(2026, 1, 1)
            ),
            ("2026-01-01", "2026-01-01"),
            ("2025-12-31", "2025-12-31"),
        ),
        (date(2026, 1, 7), ExpenseFilters(period="all_time"), (None, None), None),
    ],
)
def test_resolve_inclusive_periods(
    today: date,
    filters: ExpenseFilters,
    current: tuple[str | None, str | None],
    comparison: tuple[str, str] | None,
) -> None:
    resolved = ExpenseFilterService().resolve(filters, today)
    assert resolved.current_period.model_dump(mode="json") == dict(
        zip(("start", "end"), current)
    )
    if comparison is None:
        assert resolved.comparison_period is None
        assert resolved.comparison_query is None
        assert resolved.current_query.start is resolved.current_query.end is None
    else:
        assert resolved.comparison_period.model_dump(mode="json") == dict(
            zip(("start", "end"), comparison)
        )


def test_default_clock_and_utc_bounds(monkeypatch: pytest.MonkeyPatch) -> None:
    class FixedClock(datetime):
        @classmethod
        def now(cls, tz: timezone | None = None) -> datetime:
            assert tz == LOCAL
            return datetime(2026, 1, 4, 18, 30, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(expense_filters, "datetime", FixedClock)
    resolved = ExpenseFilterService().resolve(ExpenseFilters())
    assert resolved.current_period == ExpensePeriod(
        start=date(2026, 1, 5), end=date(2026, 1, 5)
    )
    assert resolved.current_query.start == "2026-01-04T18:30:00.000000Z"
    assert resolved.current_query.end == "2026-01-05T18:30:00.000000Z"
    assert resolved.comparison_query.start == "2025-12-28T18:30:00.000000Z"
    assert resolved.comparison_query.end == "2025-12-29T18:30:00.000000Z"


@pytest.mark.parametrize(
    "values",
    [
        {"period": "custom"},
        {"period": "custom", "start": "2026-01-01"},
        {"period": "custom", "end": "2026-01-01"},
        {"period": "custom", "start": "2026-01-02", "end": "2026-01-01"},
        {"period": "custom", "start": "0001-01-01", "end": "0001-01-01"},
        {"period": "custom", "start": "9999-12-30", "end": "9999-12-31"},
        {"period": "all_time", "start": "2026-01-01"},
        {"end": "2026-01-01"},
        {"min_amount": "-1"},
        {"min_amount": "NaN"},
        {"max_amount": "Infinity"},
        {"max_amount": "1.001"},
        {"max_amount": "1000000000.01"},
        {"min_amount": "2", "max_amount": "1"},
    ],
)
def test_invalid_filter_values(values: dict[str, str]) -> None:
    with pytest.raises(ExpenseValidationError):
        ExpenseFilterService().resolve(
            ExpenseFilters.model_validate(values), date(2026, 1, 7)
        )


@pytest.mark.parametrize(
    "value", ["2026-02-30", "2026-01-01T00:00:00Z", "1767225600", 0]
)
def test_invalid_date_shape(value: object) -> None:
    with pytest.raises(ValidationError):
        ExpenseFilters.model_validate({"period": "custom", "start": value})


def test_query_preserves_non_date_filters() -> None:
    filters = ExpenseFilters(
        category="dining",
        currency="USD",
        min_amount="0",
        max_amount="1000000000",
        search="  Straße  ",
    )
    resolved = ExpenseFilterService().resolve(filters, date(2026, 1, 7))
    for query, period in (
        (resolved.current_query, resolved.current_period),
        (resolved.comparison_query, resolved.comparison_period),
    ):
        assert query.category == "dining" and query.currency == "USD"
        assert query.minimum == 0 and query.maximum == 100000000000
        assert query.search == "Straße" and query.name is None
        assert query.start == utc_text(period.start)


def test_unicode_name_or_description_search(tmp_path: Path) -> None:
    path = tmp_path / "search.db"
    migrate(path)
    database = Database(path)
    service = ExpenseService(database)

    async def exercise() -> None:
        try:
            records = await service.create_many(
                [
                    ExpenseInput(
                        name=name,
                        description=description,
                        amount=amount,
                        category=category,
                        expense_date=when,
                    )
                    for name, description, amount, category, when in [
                        ("Straße", "", "1", "dining", "2026-01-04T18:30:00Z"),
                        ("Lunch", "STRASSE", "2", "dining", "2026-01-05T18:29:59Z"),
                        ("Lunch", "Straße", "2", "dining", "2026-01-05T18:30:00Z"),
                        ("STRASSE", "", "3", "dining", "2026-01-05"),
                        ("Straße", "", "1", "other", "2026-01-05"),
                        ("100%_", "", "1", "dining", "2026-01-05"),
                    ]
                ]
            )
            filter_service = ExpenseFilterService()
            resolved = filter_service.resolve(
                ExpenseFilters(
                    search="strasse", category="dining", min_amount="1", max_amount="2"
                ),
                date(2026, 1, 5),
            )
            async with database.sessions() as session:
                repository = ExpenseRepository(session)
                matched = await repository.history(resolved.current_query)
                assert [item.id for item in matched] == [records[1].id, records[0].id]
                literal = filter_service.resolve(
                    ExpenseFilters(period="all_time", search="%_")
                )
                assert [
                    item.id for item in await repository.history(literal.current_query)
                ] == [records[5].id]
            legacy = await service.history(
                name="strasse",
                category="dining",
                start=date(2026, 1, 5),
                end=date(2026, 1, 5),
                max_amount="2",
            )
            assert [item.id for item in legacy.expenses] == [records[0].id]
        finally:
            await database.close()

    asyncio.run(exercise())
