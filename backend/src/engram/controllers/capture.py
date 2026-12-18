from fastapi import APIRouter

from engram.domain_model.dtos.capture import CapturePreview, CaptureRequest, SaveRequest
from engram.domain_model.dtos.expense import ExpenseOutput
from engram.services.capture import CaptureService
from engram.services.expenses import ExpenseService


class CaptureController:
    def __init__(self, capture: CaptureService, expenses: ExpenseService) -> None:
        self.capture = capture
        self.expenses = expenses
        self.router = APIRouter(prefix="/api/capture")
        self.router.add_api_route(
            "/preview", self.preview, methods=["POST"], response_model=CapturePreview
        )
        self.router.add_api_route(
            "/save",
            self.save,
            methods=["POST"],
            response_model=list[ExpenseOutput],
            status_code=201,
        )

    async def preview(self, data: CaptureRequest) -> CapturePreview:
        return await self.capture.preview(data.text)

    async def save(self, data: SaveRequest) -> list[ExpenseOutput]:
        return await self.expenses.create_many(data.records)
