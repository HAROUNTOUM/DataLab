"""Request and response schemas. Responses never include hashes or secrets."""

from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field

T = TypeVar("T")

MAX_FLAG_LENGTH = 200


class ApiResponse(BaseModel, Generic[T]):
    success: bool
    data: T | None = None
    error: str | None = None


class StrictModel(BaseModel):
    """Rejects unknown fields, so clients cannot smuggle in points or identities."""

    model_config = ConfigDict(extra="forbid")


class RegisterRequest(StrictModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ParticipantOut(BaseModel):
    id: str
    email: EmailStr
    display_name: str


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class FlagSubmitRequest(StrictModel):
    session_id: str = Field(min_length=1, max_length=64)
    level: int = Field(ge=1, le=100)
    flag: str = Field(min_length=1, max_length=MAX_FLAG_LENGTH)


class FlagSubmitOut(BaseModel):
    status: Literal["correct", "incorrect", "already_captured", "locked"]
    points_awarded: int
    total_score: int
    current_level: int
    session_status: str


class SessionOut(BaseModel):
    id: str
    current_level: int
    total_score: int
    status: str
    started_at: datetime


class LevelOut(BaseModel):
    sequence_number: int
    title: str
    difficulty: str
    description: str
    points: int
    is_final: bool
    status: Literal["locked", "unlocked", "captured"]


class ProgressOut(BaseModel):
    session_id: str
    current_level: int
    total_score: int
    max_score: int
    status: str
    captured_levels: list[int]
    final_audit_available: bool


class LeaderboardRow(BaseModel):
    rank: int
    display_name: str
    total_score: int
