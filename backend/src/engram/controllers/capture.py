from fastapi import APIRouter

from engram.domain_model.dtos.capture import CapturePreview, CaptureRequest, SaveRequest
from engram.domain_model.dtos.expense import ExpenseOutput
from engram.services.capture import CaptureService
from engram.services.tools import ToolRegistry


class CaptureController:
    def __init__(self, capture: CaptureService, registry: ToolRegistry) -> None:
        self.capture = capture
        self.registry = registry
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
        return await self.registry.dispatch("create", data.model_dump(mode="json"))
