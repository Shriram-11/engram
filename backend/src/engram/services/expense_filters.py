from datetime import date, datetime, timedelta

from engram.domain_model.dtos.expense_filters import (
    ExpenseFilters,
    ExpensePeriod,
    ResolvedExpenseFilters,
)
from engram.domain_model.dtos.expense_query import ExpenseQuery
from engram.domain_model.errors import ExpenseValidationError
from engram.domain_model.expense_values import LOCAL, minor_units, utc_text


class ExpenseFilterService:
    @staticmethod
    def _resolve_periods(
        filters: ExpenseFilters, today: date
    ) -> tuple[ExpensePeriod, ExpensePeriod | None]:
        if filters.period == "custom":
            start, end = filters.start, filters.end
            if start is None or end is None:
                raise ExpenseValidationError(
                    "Custom period requires start and end dates"
                )
            if start > end:
                raise ExpenseValidationError("Start date must precede end date")
            length = (end - start).days + 1
            return ExpensePeriod(start=start, end=end), ExpensePeriod(
                start=start - timedelta(days=length), end=start - timedelta(days=1)
            )

        if filters.start is not None or filters.end is not None:
            raise ExpenseValidationError("Start and end dates require a custom period")
        if filters.period == "all_time":
            return ExpensePeriod(), None
        if filters.period == "this_month":
            start = today.replace(day=1)
            previous_month_end = start - timedelta(days=1)
            return ExpensePeriod(start=start, end=today), ExpensePeriod(
                start=previous_month_end.replace(day=1),
                end=previous_month_end.replace(
                    day=min(today.day, previous_month_end.day)
                ),
            )

        monday = today - timedelta(days=today.weekday())
        start, end = monday, today
        if filters.period == "last_week":
            start = monday - timedelta(days=7)
            end = monday - timedelta(days=1)
        return ExpensePeriod(start=start, end=end), ExpensePeriod(
            start=start - timedelta(days=7), end=end - timedelta(days=7)
        )

    @staticmethod
    def _query_for_period(base: ExpenseQuery, period: ExpensePeriod) -> ExpenseQuery:
        return base.model_copy(
            update={
                "start": utc_text(period.start) if period.start is not None else None,
                "end": (
                    utc_text(period.end + timedelta(days=1))
                    if period.end is not None
                    else None
                ),
            }
        )

    def resolve(
        self, filters: ExpenseFilters, today: date | None = None
    ) -> ResolvedExpenseFilters:
        try:
            minimum = (
                minor_units(filters.min_amount, allow_zero=True)
                if filters.min_amount is not None
                else None
            )
            maximum = (
                minor_units(filters.max_amount, allow_zero=True)
                if filters.max_amount is not None
                else None
            )
        except ValueError as error:
            raise ExpenseValidationError(str(error)) from error
        if minimum is not None and maximum is not None and minimum > maximum:
            raise ExpenseValidationError("Minimum amount must not exceed maximum")

        base = ExpenseQuery(
            category=filters.category,
            currency=filters.currency,
            minimum=minimum,
            maximum=maximum,
            search=filters.search.strip() if filters.search else None,
        )
        try:
            current, comparison = self._resolve_periods(
                filters, today if today is not None else datetime.now(LOCAL).date()
            )
            return ResolvedExpenseFilters(
                current_period=current,
                comparison_period=comparison,
                current_query=self._query_for_period(base, current),
                comparison_query=(
                    self._query_for_period(base, comparison)
                    if comparison is not None
                    else None
                ),
            )
        except ExpenseValidationError:
            raise
        except OverflowError as error:
            raise ExpenseValidationError(
                "Date is outside the supported range"
            ) from error
        except ValueError as error:
            raise ExpenseValidationError(str(error)) from error
