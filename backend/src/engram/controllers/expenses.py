from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Query

from engram.domain_model.dtos.expense import (
    ExpenseHistory,
    ExpenseInput,
    ExpenseOutput,
    ExpenseStats,
    MonthlyExpenseStats,
)
from engram.domain_model.dtos.expense_history import (
    ExpenseHistoryFilters,
    ExpenseHistoryPage,
)
from engram.domain_model.errors import ExpenseNotFoundError
from engram.domain_model.expense_values import Category, Currency
from engram.services.expenses import ExpenseService


class ExpenseController:
    def __init__(self, service: ExpenseService):
        self.service = service
        self.router = APIRouter(prefix="/api/expenses")
        self.router.add_api_route(
            "/batch",
            self.create_many,
            methods=["POST"],
            status_code=201,
            response_model=list[ExpenseOutput],
        )
        self.router.add_api_route(
            "",
            self.create,
            methods=["POST"],
            status_code=201,
            response_model=ExpenseOutput,
        )
        self.router.add_api_route(
            "",
            self.history,
            methods=["GET"],
            response_model=ExpenseHistory,
            response_model_exclude_unset=True,
        )
        self.router.add_api_route(
            "/history",
            self.history_page,
            methods=["GET"],
            response_model=ExpenseHistoryPage,
        )
        self.router.add_api_route(
            "/stats/overall",
            self.overall,
            methods=["GET"],
            response_model=ExpenseStats,
            response_model_exclude_unset=True,
        )
        self.router.add_api_route(
            "/stats/month/{month}",
            self.monthly,
            methods=["GET"],
            response_model=MonthlyExpenseStats,
            response_model_exclude_unset=True,
        )
        self.router.add_api_route(
            "/{identifier}", self.get, methods=["GET"], response_model=ExpenseOutput
        )
        self.router.add_api_route(
            "/{identifier}", self.update, methods=["PUT"], response_model=ExpenseOutput
        )
        self.router.add_api_route(
            "/{identifier}", self.delete, methods=["DELETE"], status_code=204
        )

    async def create(self, data: ExpenseInput):
        return await self.service.create(data)

    async def create_many(
        self, records: Annotated[list[ExpenseInput], Body(min_length=1)]
    ) -> list[ExpenseOutput]:
        return await self.service.create_many(records)

    async def history(
        self,
        start: date | None = None,
        end: date | None = None,
        category: Category | None = None,
        currency: Currency | None = None,
        name: str | None = None,
        min_amount: str | None = None,
        max_amount: str | None = None,
        order: Literal["asc", "desc"] = "desc",
    ):
        return await self.service.history(
            start, end, category, currency, name, min_amount, max_amount, order
        )

    async def history_page(
        self, filters: Annotated[ExpenseHistoryFilters, Query()]
    ) -> ExpenseHistoryPage:
        return await self.service.history_page(filters)

    async def overall(self):
        return await self.service.stats()

    async def monthly(self, month: str):
        return await self.service.stats(month)

    async def get(self, identifier: int):
        item = await self.service.get(identifier)
        if item is None:
            raise ExpenseNotFoundError("Expense not found")
        return item

    async def update(self, identifier: int, data: ExpenseInput):
        item = await self.service.update(identifier, data)
        if item is None:
            raise ExpenseNotFoundError("Expense not found")
        return item

    async def delete(self, identifier: int):
        if not await self.service.delete(identifier):
            raise ExpenseNotFoundError("Expense not found")
