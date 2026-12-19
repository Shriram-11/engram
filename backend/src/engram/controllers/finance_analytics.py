from typing import Annotated

from fastapi import APIRouter, Query

from engram.domain_model.dtos.finance_overview import FinanceOverview
from engram.domain_model.dtos.income import FinanceFilters
from engram.services.finance_analytics import FinanceAnalyticsService


class FinanceAnalyticsController:
    def __init__(self, service: FinanceAnalyticsService) -> None:
        self.service = service
        self.router = APIRouter(prefix="/api/finance")
        self.router.add_api_route(
            "/overview", self.overview, methods=["GET"], response_model=FinanceOverview
        )

    async def overview(
        self, filters: Annotated[FinanceFilters, Query()]
    ) -> FinanceOverview:
        return await self.service.overview(filters)
