import asyncio
from datetime import date
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from engram.domain_model.dtos.expense import ExpenseInput
from engram.domain_model.dtos.expense_filters import ExpenseFilters
from engram.domain_model.dtos.expense_insights import InsightSelection
from engram.domain_model.errors import ModelOutputError, ModelUnavailableError
from engram.main import create_app
from engram.services.expense_analytics import ExpenseAnalyticsService
from engram.services.expense_filters import ExpenseFilterService
from engram.services.expense_insights import ExpenseInsightsService
from engram.services.expenses import ExpenseService
from engram.services.ollama import OllamaClient
from engram.storage.database import Database
from engram.storage.sqlite import migrate


class FakeGenerator:
    def __init__(self, outcome: list[str] | Exception) -> None:
        self.outcome = outcome
        self.prompts: list[str] = []

    async def generate(
        self, prompt: str, schema: type[InsightSelection]
    ) -> InsightSelection:
        assert schema is InsightSelection
        self.prompts.append(prompt)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return schema(evidence_ids=self.outcome)


def expense(
    amount: str,
    when: str,
    currency: str = "INR",
    category: str = "dining",
    description: str = "",
) -> ExpenseInput:
    return ExpenseInput(
        name="PrivateMerchantName",
        amount=amount,
        category=category,
        currency=currency,
        description=description,
        expense_date=when,
    )


def test_insights_select_known_facts_and_exclude_raw_text(tmp_path: Path) -> None:
    path = tmp_path / "grounded.db"
    migrate(path)
    database = Database(path)

    async def exercise() -> None:
        try:
            await ExpenseService(database).create_many(
                [
                    expense("10", "2026-01-05", description="PrivateSearchPhrase"),
                    expense("5", "2026-01-06", description="PRIVATESEARCHPHRASE"),
                    expense("7.50", "2026-01-03", description="PrivateSearchPhrase"),
                    expense("500", "2026-01-05", description="UnmatchedSecret"),
                    expense(
                        "500",
                        "2026-01-05",
                        currency="USD",
                        description="PrivateSearchPhrase",
                    ),
                    expense(
                        "500",
                        "2026-01-05",
                        category="health",
                        description="PrivateSearchPhrase",
                    ),
                ]
            )
            analytics = ExpenseAnalyticsService(database, ExpenseFilterService())
            filters = ExpenseFilters(
                period="custom",
                start="2026-01-05",
                end="2026-01-06",
                currency="INR",
                category="dining",
                search="PrivateSearchPhrase",
                min_amount="5",
                max_amount="10",
            )
            generator = FakeGenerator(
                ["INR.comparison", "INR.top_category", "INR.total"]
            )
            result = await ExpenseInsightsService(analytics, generator).insights(
                filters
            )
            assert result.source == "model"
            assert [(bullet.evidence_id, bullet.text) for bullet in result.bullets] == [
                (
                    "INR.comparison",
                    "INR spending rose 100.00% (INR 7.50) compared with the prior period.",
                ),
                (
                    "INR.top_category",
                    "Dining accounted for 100.00% of INR spending (INR 15.00).",
                ),
                ("INR.total", "INR 15.00 spent across 2 expenses."),
            ]
            dashboard = await analytics.dashboard(filters)
            assert dashboard.by_currency["INR"].total_minor == 1500
            assert dashboard.by_currency["INR"].previous_total_minor == 750
            assert len(generator.prompts) == 1
            prompt = generator.prompts[0].casefold()
            for private in [
                "privatemerchantname",
                "privatesearchphrase",
                "unmatchedsecret",
                "usd",
                "500.00",
            ]:
                assert private not in prompt
        finally:
            await database.close()

    asyncio.run(exercise())


@pytest.mark.parametrize(
    "outcome",
    [
        ["INR.total", "INR.comparison", "INR.invented"],
        ["INR.total", "INR.total", "INR.top_category"],
        ["INR.total", "INR.top_category"],
        [],
        [
            "INR.total",
            "INR.comparison",
            "INR.top_category",
            "INR.daily_average",
            "INR.largest",
            "INR.peak",
        ],
        ModelUnavailableError("offline"),
        ModelOutputError("malformed JSON"),
    ],
)
def test_invalid_or_unavailable_model_returns_grounded_fallback(
    tmp_path: Path, outcome: list[str] | Exception
) -> None:
    path = tmp_path / "fallback.db"
    migrate(path)
    database = Database(path)

    async def exercise() -> None:
        try:
            await ExpenseService(database).create(expense("15", "2026-01-05"))
            analytics = ExpenseAnalyticsService(database, ExpenseFilterService())
            generator = FakeGenerator(outcome)
            service = ExpenseInsightsService(analytics, generator)
            result = await service.insights(ExpenseFilters(), date(2026, 1, 5))
            assert result.source == "fallback"
            assert [(bullet.evidence_id, bullet.text) for bullet in result.bullets] == [
                ("INR.total", "INR 15.00 spent across 1 expense."),
                ("INR.comparison", "No INR spending in the comparison period."),
                (
                    "INR.top_category",
                    "Dining accounted for 100.00% of INR spending (INR 15.00).",
                ),
                ("INR.daily_average", "Average daily spending was INR 15.00."),
                ("INR.largest", "Largest INR expense was INR 15.00."),
            ]
            assert len(generator.prompts) == 1
        finally:
            await database.close()

    asyncio.run(exercise())


def test_currency_separation_fewer_available_bullets_and_empty(tmp_path: Path) -> None:
    path = tmp_path / "currencies.db"
    migrate(path)
    database = Database(path)

    async def exercise() -> None:
        try:
            analytics = ExpenseAnalyticsService(database, ExpenseFilterService())
            offline_generator = FakeGenerator(ModelUnavailableError("offline"))
            service = ExpenseInsightsService(analytics, offline_generator)
            empty = await service.insights(
                ExpenseFilters(currency="INR"), date(2026, 1, 5)
            )
            assert empty.source == "empty" and not empty.bullets
            assert not offline_generator.prompts
            await ExpenseService(database).create_many(
                [
                    expense("15", "2026-01-05"),
                    expense("2", "2026-01-05", currency="USD"),
                    expense("3", "2025-12-29", currency="EUR"),
                ]
            )
            combined = await service.insights(ExpenseFilters(), date(2026, 1, 5))
            assert combined.source == "fallback"
            assert [
                (bullet.evidence_id, bullet.text) for bullet in combined.bullets
            ] == [
                ("EUR.total", "No EUR expenses in the selected period."),
                ("INR.total", "INR 15.00 spent across 1 expense."),
                ("USD.total", "USD 2.00 spent across 1 expense."),
                (
                    "EUR.comparison",
                    "EUR spending fell 100.00% (EUR 3.00) compared with the prior period.",
                ),
                ("INR.comparison", "No INR spending in the comparison period."),
            ]
            generator = FakeGenerator(["EUR.comparison", "EUR.total"])
            prior_only = await ExpenseInsightsService(analytics, generator).insights(
                ExpenseFilters(currency="EUR"), date(2026, 1, 5)
            )
            assert prior_only.source == "model" and len(prior_only.bullets) == 2
            assert prior_only.bullets[0].evidence_id == "EUR.comparison"
            assert (
                "INR" not in generator.prompts[0] and "USD" not in generator.prompts[0]
            )
            all_time = await service.insights(
                ExpenseFilters(period="all_time", currency="EUR")
            )
            assert all_time.source == "fallback"
            assert all(
                bullet.evidence_id != "EUR.comparison" for bullet in all_time.bullets
            )
            assert "comparison period" not in offline_generator.prompts[-1]
        finally:
            await database.close()

    asyncio.run(exercise())


def test_insights_http_route_and_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    generator = FakeGenerator(ModelUnavailableError("offline"))

    async def generate(
        self: OllamaClient, prompt: str, schema: type[InsightSelection]
    ) -> InsightSelection:
        return await generator.generate(prompt, schema)

    monkeypatch.setattr(OllamaClient, "generate", generate)
    app = create_app(tmp_path / "http.db")

    async def exercise() -> None:
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client,
        ):
            response = await client.post(
                "/api/expenses",
                json=expense("10", "2026-01-01").model_dump(mode="json"),
            )
            assert response.status_code == 201
            filters = {"period": "custom", "start": "2026-01-01", "end": "2026-01-01"}
            response = await client.post("/api/expenses/insights", json=filters)
            assert response.status_code == 200
            data = response.json()
            assert data["source"] == "fallback"
            assert data["bullets"][0] == {
                "evidence_id": "INR.total",
                "text": "INR 10.00 spent across 1 expense.",
            }
            assert len(generator.prompts) == 1
            empty = await client.post(
                "/api/expenses/insights", json={**filters, "search": "not found"}
            )
            assert empty.json() == {"source": "empty", "bullets": []}
            invalid = await client.post(
                "/api/expenses/insights", json={"period": "custom"}
            )
            assert invalid.status_code == 422
            invalid = await client.post(
                "/api/expenses/insights", json={"min_amount": "-1"}
            )
            assert invalid.status_code == 422
            assert len(generator.prompts) == 1

    asyncio.run(exercise())
