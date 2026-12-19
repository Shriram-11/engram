from fastapi import FastAPI

from engram.controllers.finance_analytics import FinanceAnalyticsController
from engram.controllers.income import IncomeController
from engram.services.expense_filters import ExpenseFilterService
from engram.services.finance_analytics import FinanceAnalyticsService
from engram.services.income import IncomeService
from engram.storage.database import Database


def register(app: FastAPI, database: Database) -> None:
    app.include_router(IncomeController(IncomeService(database)).router)
    app.include_router(
        FinanceAnalyticsController(
            FinanceAnalyticsService(database, ExpenseFilterService())
        ).router
    )
