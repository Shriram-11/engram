import os
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from engram.domain_model.errors import ModelOutputError, ModelUnavailableError

T = TypeVar("T", bound=BaseModel)


class OllamaClient:
    def __init__(self, url: str | None = None, model: str | None = None) -> None:
        self.url = (
            url or os.getenv("ENGRAM_OLLAMA_URL", "http://localhost:11434")
        ).rstrip("/")
        self.model = model or os.getenv("ENGRAM_OLLAMA_MODEL", "qwen2.5:3b")

    async def chat(self, messages: list[dict[str, str]], schema: type[T]) -> T:
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{self.url}/api/chat",
                    json={
                        "model": self.model,
                        "messages": messages,
                        "stream": False,
                        "format": schema.model_json_schema(),
                        "options": {"temperature": 0},
                    },
                )
                response.raise_for_status()
                content = response.json()["message"]["content"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            raise ModelUnavailableError(
                "Ollama is unavailable or returned an invalid response"
            ) from error
        try:
            return schema.model_validate_json(content)
        except (ValidationError, ValueError) as error:
            raise ModelOutputError(
                "Ollama returned malformed structured output"
            ) from error

    async def generate(self, prompt: str, schema: type[T]) -> T:
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{self.url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False,
                        "format": schema.model_json_schema(),
                        "options": {"temperature": 0},
                    },
                )
                response.raise_for_status()
                content = response.json()["response"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            raise ModelUnavailableError(
                "Ollama is unavailable or returned an invalid response"
            ) from error
        try:
            return schema.model_validate_json(content)
        except (ValidationError, ValueError) as error:
            raise ModelOutputError(
                "Ollama returned malformed structured output"
            ) from error
