from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas import StrictModel


class LevelAdminOut(BaseModel):
    sequence_number: int
    title: str
    difficulty: str
    description: str
    points: int
    is_final: bool
    enabled: bool


class LevelPatch(StrictModel):
    """Only presentation and points. Flags, finality and enablement are not editable here."""

    title: str | None = Field(default=None, min_length=1, max_length=120)
    difficulty: str | None = Field(default=None, min_length=1, max_length=20)
    description: str | None = Field(default=None, min_length=1, max_length=1000)
    points: int | None = Field(default=None, ge=0, le=1000)

    @model_validator(mode="after")
    def _something_to_change(self):
        if all(v is None for v in (self.title, self.difficulty, self.description, self.points)):
            raise ValueError("no fields to update")
        return self


class LevelCaptureOut(BaseModel):
    level: int
    title: str
    captures: int


class StatsOut(BaseModel):
    participants: int
    sessions_active: int
    completed: int
    hints_used_total: int
    final_audits: dict[str, int]
    level_captures: list[LevelCaptureOut]


class ParticipantAdminOut(BaseModel):
    id: str
    display_name: str
    email: str
    team: str | None
    total_score: int
    session_status: str | None


class ResetRequest(StrictModel):
    confirm: bool

    @field_validator("confirm")
    @classmethod
    def _must_confirm(cls, value: bool) -> bool:
        if not value:
            raise ValueError("confirmation required")
        return value


class FinalAuditAdminOut(BaseModel):
    id: str
    display_name: str
    status: str
    created_at: datetime
    audit: str
    coverage: list[int]
    decision_note: str | None


class DecisionRequest(StrictModel):
    decision: Literal["accepted", "rejected"]
    note: str = Field(default="", max_length=500)
