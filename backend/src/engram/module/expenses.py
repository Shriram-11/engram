from fastapi import FastAPI

from engram.controllers.expenses import ExpenseController
from engram.services.expenses import ExpenseService
from engram.storage.database import Database


def register(app: FastAPI, database: Database):
    controller = ExpenseController(ExpenseService(database))
    app.include_router(controller.router)
