from fastapi import FastAPI

from engram.controllers.capture import CaptureController
from engram.controllers.conversation import ConversationController
from engram.controllers.expenses import ExpenseController
from engram.services.capture import CaptureService
from engram.services.conversation import ConversationService
from engram.services.expenses import ExpenseService
from engram.services.ollama import OllamaClient
from engram.storage.database import Database


def register(app: FastAPI, database: Database):
    controller = ExpenseController(ExpenseService(database))
    app.include_router(controller.router)
    model = OllamaClient()
    capture = CaptureService(model)
    conversation = ConversationService(controller.service, capture, model)
    app.include_router(CaptureController(capture, conversation.registry).router)
    app.include_router(ConversationController(conversation).router)
