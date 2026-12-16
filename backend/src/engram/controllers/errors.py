from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from engram.domain_model.errors import ExpenseNotFoundError, ExpenseValidationError


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ExpenseValidationError)
    async def handle_validation_error(
        request: Request, error: ExpenseValidationError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(error)})

    @app.exception_handler(ExpenseNotFoundError)
    async def handle_not_found(
        request: Request, error: ExpenseNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(error)})
