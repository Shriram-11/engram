from fastapi import FastAPI

from engram.controllers.capture import CaptureController
from engram.controllers.conversation import ConversationController
from engram.controllers.expense_analytics import ExpenseAnalyticsController
from engram.controllers.expense_insights import ExpenseInsightsController
from engram.controllers.expenses import ExpenseController
from engram.services.capture import CaptureService
from engram.services.conversation import ConversationService
from engram.services.expense_analytics import ExpenseAnalyticsService
from engram.services.expense_filters import ExpenseFilterService
from engram.services.expense_insights import ExpenseInsightsService
from engram.services.expenses import ExpenseService
from engram.services.ollama import OllamaClient
from engram.storage.database import Database


def register(app: FastAPI, database: Database) -> None:
    filter_service = ExpenseFilterService()
    analytics = ExpenseAnalyticsService(database, filter_service)
    model = OllamaClient()
    controller = ExpenseController(
        ExpenseService(database, filter_service=filter_service)
    )
    app.include_router(ExpenseAnalyticsController(analytics).router)
    app.include_router(
        ExpenseInsightsController(ExpenseInsightsService(analytics, model)).router
    )
    app.include_router(controller.router)
    capture = CaptureService(model)
    conversation = ConversationService(controller.service, capture, model)
    app.include_router(CaptureController(capture, conversation.registry).router)
    app.include_router(ConversationController(conversation).router)
