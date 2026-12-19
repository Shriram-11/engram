from typing import Annotated

from fastapi import APIRouter, Query

from engram.domain_model.dtos.expense_dashboard import ExpenseDashboard
from engram.domain_model.dtos.expense_filters import ExpenseFilters
from engram.services.expense_analytics import ExpenseAnalyticsService


class ExpenseAnalyticsController:
    def __init__(self, service: ExpenseAnalyticsService) -> None:
        self.service = service
        self.router = APIRouter(prefix="/api/expenses")
        self.router.add_api_route(
            "/dashboard",
            self.dashboard,
            methods=["GET"],
            response_model=ExpenseDashboard,
            response_model_exclude_unset=True,
        )

    async def dashboard(
        self, filters: Annotated[ExpenseFilters, Query()]
    ) -> ExpenseDashboard:
        return await self.service.dashboard(filters)
