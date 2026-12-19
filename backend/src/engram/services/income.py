from engram.domain_model.dtos.expense_filters import ExpenseFilters
from engram.domain_model.dtos.income import (
    IncomeFilters,
    IncomeHistory,
    IncomeInput,
    IncomeOutput,
    IncomeQuery,
    IncomeValues,
)
from engram.domain_model.errors import IncomeNotFoundError
from engram.domain_model.expense_values import minor_units, utc_text
from engram.domain_model.repositories.income import IncomeRepository
from engram.services.expense_filters import ExpenseFilterService
from engram.storage.database import Database


class IncomeService:
    def __init__(
        self, database: Database, filter_service: ExpenseFilterService | None = None
    ) -> None:
        self.database = database
        self._filter_service = filter_service or ExpenseFilterService()

    @staticmethod
    def _values(data: IncomeInput) -> IncomeValues:
        return IncomeValues(
            source=data.source,
            amount_minor=minor_units(data.amount),
            currency=data.currency,
            income_date=utc_text(data.income_date),
            description=data.description,
        )

    async def create(self, data: IncomeInput) -> IncomeOutput:
        async with self.database.sessions() as session, session.begin():
            item = await IncomeRepository(session).create(self._values(data))
            return IncomeOutput.model_validate(item)

    async def get(self, identifier: int) -> IncomeOutput:
        async with self.database.sessions() as session:
            item = await IncomeRepository(session).get(identifier)
            if item is None:
                raise IncomeNotFoundError("Income not found")
            return IncomeOutput.model_validate(item)

    async def update(self, identifier: int, data: IncomeInput) -> IncomeOutput:
        async with self.database.sessions() as session, session.begin():
            item = await IncomeRepository(session).update(
                identifier, self._values(data)
            )
            if item is None:
                raise IncomeNotFoundError("Income not found")
            return IncomeOutput.model_validate(item)

    async def delete(self, identifier: int) -> None:
        async with self.database.sessions() as session, session.begin():
            if not await IncomeRepository(session).delete(identifier):
                raise IncomeNotFoundError("Income not found")

    async def history(self, filters: IncomeFilters) -> IncomeHistory:
        resolved = self._filter_service.resolve(
            ExpenseFilters(
                period=filters.period,
                start=filters.start,
                end=filters.end,
                currency=filters.currency,
                search=filters.search,
            )
        )
        current = resolved.current_query
        query = IncomeQuery(
            start=current.start,
            end=current.end,
            currency=current.currency,
            search=current.search,
            order=filters.order,
        )
        async with self.database.sessions() as session:
            records = await IncomeRepository(session).history(query)
            incomes = [IncomeOutput.model_validate(record) for record in records]
        return IncomeHistory(incomes=incomes, total_count=len(incomes))
