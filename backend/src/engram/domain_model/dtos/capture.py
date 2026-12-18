from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from engram.domain_model.dtos.expense import ExpenseInput


class ProposedExpense(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str | None
    amount: str | None
    currency: str | None
    category: str | None
    description: str | None
    date_expression: str | None


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    records: list[ProposedExpense] = Field(max_length=20)
    clarification: str | None


class CapturePreview(BaseModel):
    status: Literal["ready", "clarification"]
    records: list[ExpenseInput] = Field(default_factory=list)
    clarification: str | None = None
    defaults: list[str] = Field(default_factory=list)


class CaptureRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000, pattern=r".*\S.*")


class SaveRequest(BaseModel):
    records: list[ExpenseInput] = Field(min_length=1, max_length=20)
