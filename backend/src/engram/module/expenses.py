from fastapi import FastAPI

from engram.controllers.capture import CaptureController
from engram.controllers.expenses import ExpenseController
from engram.services.capture import CaptureService
from engram.services.expenses import ExpenseService
from engram.services.ollama import OllamaClient
from engram.storage.database import Database


def register(app: FastAPI, database: Database):
    controller = ExpenseController(ExpenseService(database))
    app.include_router(controller.router)
    app.include_router(
        CaptureController(CaptureService(OllamaClient()), controller.service).router
    )
