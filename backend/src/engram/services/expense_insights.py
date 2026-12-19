import json
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from itertools import zip_longest
from typing import Protocol

from pydantic import ValidationError

from engram.domain_model.dtos.expense_dashboard import (
    DashboardCurrencyStats,
    ExpenseDashboard,
    TrendGranularity,
)
from engram.domain_model.dtos.expense_filters import ExpenseFilters
from engram.domain_model.dtos.expense_insights import (
    ExpenseInsightBullet,
    ExpenseInsights,
    InsightSelection,
)
from engram.domain_model.errors import ModelOutputError, ModelUnavailableError
from engram.domain_model.expense_values import Currency
from engram.services.expense_analytics import ExpenseAnalyticsService


class InsightGenerator(Protocol):
    async def generate(
        self, prompt: str, schema: type[InsightSelection]
    ) -> InsightSelection: ...


class ExpenseInsightsService:
    def __init__(
        self, analytics: ExpenseAnalyticsService, generator: InsightGenerator
    ) -> None:
        self.analytics = analytics
        self.generator = generator

    @staticmethod
    def _money(currency: Currency, amount_minor: int) -> str:
        return f"{currency} {Decimal(amount_minor) / 100:,.2f}"

    @classmethod
    def _comparison(
        cls, currency: Currency, stats: DashboardCurrencyStats
    ) -> ExpenseInsightBullet | None:
        if stats.previous_total_minor is None:
            return None
        if stats.previous_total_minor == 0:
            text = f"No {currency} spending in the comparison period."
        else:
            assert stats.delta_minor is not None and stats.delta_percent is not None
            if stats.delta_minor == 0:
                text = f"{currency} spending was unchanged from the comparison period."
            else:
                direction = "rose" if stats.delta_minor > 0 else "fell"
                change = cls._money(currency, abs(stats.delta_minor))
                text = (
                    f"{currency} spending {direction} {abs(stats.delta_percent):.2f}% "
                    f"({change}) compared with the prior period."
                )
        return ExpenseInsightBullet(evidence_id=f"{currency}.comparison", text=text)

    @classmethod
    def _currency_candidates(
        cls,
        currency: Currency,
        stats: DashboardCurrencyStats,
        granularity: TrendGranularity,
    ) -> list[ExpenseInsightBullet]:
        if not stats.count and not stats.previous_total_minor:
            return []

        count_label = "expense" if stats.count == 1 else "expenses"
        total_text = (
            f"{cls._money(currency, stats.total_minor)} spent across {stats.count} {count_label}."
            if stats.count
            else f"No {currency} expenses in the selected period."
        )
        candidates = [
            ExpenseInsightBullet(evidence_id=f"{currency}.total", text=total_text)
        ]
        comparison = cls._comparison(currency, stats)
        if comparison is not None:
            candidates.append(comparison)
        if not stats.count:
            return candidates

        assert (
            stats.average_daily_minor is not None and stats.largest_expense is not None
        )
        category, category_amount = min(
            stats.by_category.items(), key=lambda item: (-item[1], item[0])
        )
        share = (Decimal(category_amount) * 100 / stats.total_minor).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        candidates.extend(
            [
                ExpenseInsightBullet(
                    evidence_id=f"{currency}.top_category",
                    text=(
                        f"{category.capitalize()} accounted for {share:.2f}% of {currency} spending "
                        f"({cls._money(currency, category_amount)})."
                    ),
                ),
                ExpenseInsightBullet(
                    evidence_id=f"{currency}.daily_average",
                    text=f"Average daily spending was {cls._money(currency, stats.average_daily_minor)}.",
                ),
                ExpenseInsightBullet(
                    evidence_id=f"{currency}.largest",
                    text=f"Largest {currency} expense was {cls._money(currency, stats.largest_expense.amount_minor)}.",
                ),
            ]
        )
        peak = max(stats.trend, key=lambda bucket: bucket.total_minor)
        length = {"day": 10, "month": 7, "year": 4}[granularity]
        candidates.append(
            ExpenseInsightBullet(
                evidence_id=f"{currency}.peak",
                text=(
                    f"Peak {currency} {granularity} ({peak.date.isoformat()[:length]}) "
                    f"totaled {cls._money(currency, peak.total_minor)}."
                ),
            )
        )
        return candidates

    @classmethod
    def _candidates(cls, dashboard: ExpenseDashboard) -> list[ExpenseInsightBullet]:
        currency_groups = [
            cls._currency_candidates(currency, stats, dashboard.granularity)
            for currency, stats in sorted(dashboard.by_currency.items())
        ]
        return [
            bullet
            for row in zip_longest(*currency_groups)
            for bullet in row
            if bullet is not None
        ]

    async def insights(
        self, filters: ExpenseFilters, today: date | None = None
    ) -> ExpenseInsights:
        dashboard = await self.analytics.dashboard(filters, today)
        candidates = self._candidates(dashboard)
        if not candidates:
            return ExpenseInsights(source="empty", bullets=[])

        minimum, maximum = min(3, len(candidates)), min(5, len(candidates))
        evidence = {bullet.evidence_id: bullet for bullet in candidates}
        prompt = (
            f"Select and rank {minimum} to {maximum} spending insight evidence IDs from the list below. "
            "Prioritize key totals and meaningful comparisons and represent the currencies present. "
            "Return only JSON with the evidence_ids array. Use only the IDs from the list, "
            "without duplicates. Do not write any insight text or calculate new facts.\n"
            + json.dumps([bullet.model_dump() for bullet in candidates])
        )
        try:
            selection = InsightSelection.model_validate(
                await self.generator.generate(prompt, InsightSelection)
            )
            ids = selection.evidence_ids
            if (
                not minimum <= len(ids) <= maximum
                or len(ids) != len(set(ids))
                or any(identifier not in evidence for identifier in ids)
            ):
                raise ModelOutputError("Model selected invalid insight evidence")
            return ExpenseInsights(
                source="model", bullets=[evidence[identifier] for identifier in ids]
            )
        except (ModelOutputError, ModelUnavailableError, ValidationError):
            return ExpenseInsights(source="fallback", bullets=candidates[:maximum])
