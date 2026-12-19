from sqlalchemy import Select, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from engram.domain_model.dtos.income import IncomeQuery, IncomeValues
from engram.domain_model.models.income import Income


class IncomeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, identifier: int) -> Income | None:
        return await self.session.get(Income, identifier)

    async def create(self, values: IncomeValues) -> Income:
        item = Income(**values.model_dump())
        self.session.add(item)
        await self.session.flush()
        return item

    async def update(self, identifier: int, values: IncomeValues) -> Income | None:
        result = await self.session.scalars(
            update(Income)
            .where(Income.id == identifier)
            .values(**values.model_dump())
            .returning(Income)
        )
        return result.one_or_none()

    async def delete(self, identifier: int) -> bool:
        result = await self.session.scalars(
            delete(Income).where(Income.id == identifier).returning(Income.id)
        )
        return result.one_or_none() is not None

    @staticmethod
    def history_select(filters: IncomeQuery) -> Select[tuple[Income]]:
        query = select(Income)
        if filters.start is not None:
            query = query.where(Income.income_date >= filters.start)
        if filters.end is not None:
            query = query.where(Income.income_date < filters.end)
        if filters.currency is not None:
            query = query.where(Income.currency == filters.currency)
        if filters.search:
            search = filters.search.casefold()
            query = query.where(
                or_(
                    func.instr(func.casefold(Income.source), search) > 0,
                    func.instr(func.casefold(Income.description), search) > 0,
                )
            )
        columns = (Income.income_date, Income.id)
        return query.order_by(
            *(
                column.asc() if filters.order == "asc" else column.desc()
                for column in columns
            )
        )

    async def history(self, filters: IncomeQuery | None = None) -> list[Income]:
        result = await self.session.scalars(
            self.history_select(filters or IncomeQuery())
        )
        return list(result)
