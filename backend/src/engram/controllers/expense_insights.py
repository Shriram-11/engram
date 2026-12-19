from fastapi import APIRouter

from engram.domain_model.dtos.expense_filters import ExpenseFilters
from engram.domain_model.dtos.expense_insights import ExpenseInsights
from engram.services.expense_insights import ExpenseInsightsService


class ExpenseInsightsController:
    def __init__(self, service: ExpenseInsightsService) -> None:
        self.service = service
        self.router = APIRouter(prefix="/api/expenses")
        self.router.add_api_route(
            "/insights", self.insights, methods=["POST"], response_model=ExpenseInsights
        )

    async def insights(self, filters: ExpenseFilters) -> ExpenseInsights:
        return await self.service.insights(filters)
