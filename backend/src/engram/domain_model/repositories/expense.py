from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from engram.domain_model.dtos.expense import ExpenseOutput
from engram.domain_model.models.expense import Expense


class ExpenseRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, identifier: int) -> ExpenseOutput | None:
        item = await self.session.get(Expense, identifier)
        return ExpenseOutput.model_validate(item) if item else None

    async def create(self, values: dict) -> ExpenseOutput:
        item = Expense(**values)
        self.session.add(item)
        await self.session.flush()
        return ExpenseOutput.model_validate(item)

    async def update(self, identifier: int, values: dict) -> ExpenseOutput | None:
        item = await self.session.get(Expense, identifier)
        if item is None:
            return None
        for key, value in values.items():
            setattr(item, key, value)
        await self.session.flush()
        return ExpenseOutput.model_validate(item)

    async def delete(self, identifier: int) -> bool:
        item = await self.session.get(Expense, identifier)
        if item is None:
            return False
        await self.session.delete(item)
        await self.session.flush()
        return True

    async def history(self, start=None, end=None, category=None, currency=None,
                      name=None, minimum=None, maximum=None, order="desc") -> list[ExpenseOutput]:
        query = select(Expense)
        for condition, value in (
            (Expense.expense_date >= start if start is not None else None, start),
            (Expense.expense_date < end if end is not None else None, end),
            (Expense.category == category, category),
            (Expense.currency == currency, currency),
            (func.instr(func.casefold(Expense.name), name.casefold()) > 0 if name else None, name),
            (Expense.amount_minor >= minimum if minimum is not None else None, minimum),
            (Expense.amount_minor <= maximum if maximum is not None else None, maximum),
        ):
            if value is not None and condition is not None:
                query = query.where(condition)
        columns = (Expense.expense_date, Expense.id)
        query = query.order_by(*(column.asc() if order == "asc" else column.desc() for column in columns))
        result = await self.session.scalars(query)
        return [ExpenseOutput.model_validate(item) for item in result]
