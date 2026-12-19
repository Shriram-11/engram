from fastapi import FastAPI

from engram.controllers.income import IncomeController
from engram.services.income import IncomeService
from engram.storage.database import Database


def register(app: FastAPI, database: Database) -> None:
    app.include_router(IncomeController(IncomeService(database)).router)
