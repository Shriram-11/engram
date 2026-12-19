from typing import Annotated

from fastapi import APIRouter, Query

from engram.domain_model.dtos.income import (
    IncomeFilters,
    IncomeHistory,
    IncomeInput,
    IncomeOutput,
)
from engram.services.income import IncomeService


class IncomeController:
    def __init__(self, service: IncomeService) -> None:
        self.service = service
        self.router = APIRouter(prefix="/api/incomes")
        self.router.add_api_route(
            "",
            self.create,
            methods=["POST"],
            status_code=201,
            response_model=IncomeOutput,
        )
        self.router.add_api_route(
            "", self.history, methods=["GET"], response_model=IncomeHistory
        )
        self.router.add_api_route(
            "/{identifier}", self.get, methods=["GET"], response_model=IncomeOutput
        )
        self.router.add_api_route(
            "/{identifier}", self.update, methods=["PUT"], response_model=IncomeOutput
        )
        self.router.add_api_route(
            "/{identifier}", self.delete, methods=["DELETE"], status_code=204
        )

    async def create(self, data: IncomeInput) -> IncomeOutput:
        return await self.service.create(data)

    async def history(
        self, filters: Annotated[IncomeFilters, Query()]
    ) -> IncomeHistory:
        return await self.service.history(filters)

    async def get(self, identifier: int) -> IncomeOutput:
        return await self.service.get(identifier)

    async def update(self, identifier: int, data: IncomeInput) -> IncomeOutput:
        return await self.service.update(identifier, data)

    async def delete(self, identifier: int) -> None:
        await self.service.delete(identifier)
