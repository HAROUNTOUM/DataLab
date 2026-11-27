from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas import StrictModel

MIN_AUDIT_CHARS = 200
MAX_AUDIT_CHARS = 8000


class AuditRequest(StrictModel):
    session_id: str = Field(min_length=1, max_length=64)
    audit: str = Field(max_length=MAX_AUDIT_CHARS)

    @field_validator("audit")
    @classmethod
    def _long_enough(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < MIN_AUDIT_CHARS:
            raise ValueError("audit is too short")
        return stripped


class CriterionOut(BaseModel):
    id: str
    title: str
    passed: bool
    comment: str


class AuditResultOut(BaseModel):
    submission_id: str
    status: Literal["accepted", "rejected"]
    criteria: list[CriterionOut]
    missing_levels: list[int]
    points_awarded: int
    total_score: int
    attempts_remaining: int


class SubmissionSummaryOut(BaseModel):
    id: str
    status: str
    created_at: datetime
    criteria: list[CriterionOut]
    missing_levels: list[int]
