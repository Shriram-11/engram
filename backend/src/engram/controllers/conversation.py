from fastapi import APIRouter

from engram.domain_model.dtos.conversation import (
    ConfirmationRequest,
    ConversationRequest,
    ConversationResponse,
)
from engram.services.conversation import ConversationService


class ConversationController:
    def __init__(self, service: ConversationService) -> None:
        self.service = service
        self.router = APIRouter(prefix="/api/conversation")
        self.router.add_api_route(
            "",
            self.converse,
            methods=["POST"],
            response_model=ConversationResponse,
            response_model_exclude_none=True,
        )
        self.router.add_api_route(
            "/confirm",
            self.confirm,
            methods=["POST"],
            response_model=ConversationResponse,
            response_model_exclude_none=True,
        )

    async def converse(self, data: ConversationRequest) -> dict:
        return await self.service.converse(data.text, data.conversation_id)

    async def confirm(self, data: ConfirmationRequest) -> dict:
        return await self.service.confirm(data.token, data.cancel)
