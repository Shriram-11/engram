from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ExpenseInsightBullet(BaseModel):
    model_config = ConfigDict(frozen=True)

    evidence_id: str
    text: str


class ExpenseInsights(BaseModel):
    model_config = ConfigDict(frozen=True)

    source: Literal["model", "fallback", "empty"]
    bullets: list[ExpenseInsightBullet]


class InsightSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_ids: list[str] = Field(min_length=1, max_length=5)
