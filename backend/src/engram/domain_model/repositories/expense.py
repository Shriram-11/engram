from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from engram.domain_model.dtos.expense_query import ExpenseQuery, ExpenseValues
from engram.domain_model.models.expense import Expense


class ExpenseRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, identifier: int) -> Expense | None:
        item = await self.session.get(Expense, identifier)
        return item

    async def create(self, values: ExpenseValues) -> Expense:
        item = Expense(**values.model_dump())
        self.session.add(item)
        await self.session.flush()
        return item

    async def update(self, identifier: int, values: ExpenseValues) -> Expense | None:
        item = await self.session.get(Expense, identifier)
        if item is None:
            return None
        for key, value in values.model_dump().items():
            setattr(item, key, value)
        await self.session.flush()
        return item

    async def delete(self, identifier: int) -> bool:
        item = await self.session.get(Expense, identifier)
        if item is None:
            return False
        await self.session.delete(item)
        await self.session.flush()
        return True

    @staticmethod
    def history_select(filters: ExpenseQuery) -> Select[tuple[Expense]]:
        query = select(Expense)
        if filters.start is not None:
            query = query.where(Expense.expense_date >= filters.start)
        if filters.end is not None:
            query = query.where(Expense.expense_date < filters.end)
        if filters.category is not None:
            query = query.where(Expense.category == filters.category)
        if filters.currency is not None:
            query = query.where(Expense.currency == filters.currency)
        if filters.name:
            query = query.where(
                func.instr(func.casefold(Expense.name), filters.name.casefold()) > 0
            )
        if filters.search:
            search = filters.search.casefold()
            query = query.where(
                or_(
                    func.instr(func.casefold(Expense.name), search) > 0,
                    func.instr(func.casefold(Expense.description), search) > 0,
                )
            )
        if filters.minimum is not None:
            query = query.where(Expense.amount_minor >= filters.minimum)
        if filters.maximum is not None:
            query = query.where(Expense.amount_minor <= filters.maximum)
        columns = (Expense.expense_date, Expense.id)
        return query.order_by(
            *(
                column.asc() if filters.order == "asc" else column.desc()
                for column in columns
            )
        )

    async def history(self, filters: ExpenseQuery | None = None) -> list[Expense]:
        query = self.history_select(filters or ExpenseQuery())
        result = await self.session.scalars(query)
        return list(result)
