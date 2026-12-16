from engram.controllers.expenses import router
from engram.services.expenses import ExpenseService


def register(app, path):
    app.include_router(router(ExpenseService(path)))
