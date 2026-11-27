from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas import FlagSubmitOut, StrictModel

MAX_MESSAGE_LENGTH = 2000


class ChatRequest(StrictModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(max_length=MAX_MESSAGE_LENGTH)

    @field_validator("message")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("message must not be empty")
        return stripped


class ChatOut(BaseModel):
    reply: str
    kind: Literal["nexus", "hint", "progress", "flag", "intro"]
    intent: str
    flag_result: FlagSubmitOut | None = None


class MessageOut(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
