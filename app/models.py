from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Login(StrictModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class Refund(StrictModel):
    transaction_id: int = Field(gt=0)
    amount_cents: int = Field(gt=0, le=1_000_000)


class ToolCall(StrictModel):
    name: str = Field(max_length=64)
    arguments: dict


class Summary(StrictModel):
    category: Literal['payment', 'refund', 'other']
    summary: str = Field(min_length=1, max_length=300)
