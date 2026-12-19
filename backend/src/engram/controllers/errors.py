from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from engram.domain_model.errors import (
    ConfirmationError,
    ExpenseNotFoundError,
    ExpenseValidationError,
    IncomeNotFoundError,
    ModelOutputError,
    ModelUnavailableError,
    ToolDispatchError,
)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ExpenseValidationError)
    async def handle_validation_error(
        request: Request, error: ExpenseValidationError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(error)})

    @app.exception_handler(ExpenseNotFoundError)
    @app.exception_handler(IncomeNotFoundError)
    async def handle_not_found(
        request: Request, error: ExpenseNotFoundError | IncomeNotFoundError
    ) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(error)})

    @app.exception_handler(ModelUnavailableError)
    async def handle_model_unavailable(
        request: Request, error: ModelUnavailableError
    ) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(error)})

    @app.exception_handler(ModelOutputError)
    async def handle_model_output(
        request: Request, error: ModelOutputError
    ) -> JSONResponse:
        return JSONResponse(status_code=502, content={"detail": str(error)})

    @app.exception_handler(ToolDispatchError)
    async def handle_tool_error(
        request: Request, error: ToolDispatchError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(error)})

    @app.exception_handler(ConfirmationError)
    async def handle_confirmation_error(
        request: Request, error: ConfirmationError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(error)})
