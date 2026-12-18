from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel, ValidationError

from engram.domain_model.errors import ToolDispatchError


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[
            str, tuple[type[BaseModel], Callable[..., Awaitable[Any]]]
        ] = {}

    def register(
        self, name: str, schema: type[BaseModel], handler: Callable[..., Awaitable[Any]]
    ) -> None:
        if name in self._tools:
            raise ValueError("Duplicate tool")
        self._tools[name] = (schema, handler)

    async def dispatch(self, name: str, arguments: dict) -> Any:
        if name not in self._tools:
            raise ToolDispatchError("Unknown tool")
        schema, handler = self._tools[name]
        try:
            validated = schema.model_validate(arguments)
        except ValidationError as error:
            raise ToolDispatchError("Invalid tool arguments") from error
        return await handler(validated)
