"""Schemas for teams and per-team LLM keys. No response model ever carries a key or ciphertext."""

import re
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, SecretStr, field_validator

from app.config import get_settings
from app.schemas import StrictModel

_API_KEY_RE = re.compile(r"^[\x21-\x7e]{8,512}$")  # printable ASCII, no whitespace
_MODEL_RE = re.compile(r"^[A-Za-z0-9._:/-]{1,200}$")


class TeamCreateRequest(StrictModel):
    name: str = Field(min_length=2, max_length=60)


class TeamJoinRequest(StrictModel):
    join_code: str = Field(min_length=1, max_length=64)


class TeamOut(BaseModel):
    id: int
    name: str
    role: Literal["admin", "member"]
    join_code: str | None = None  # visible to the team admin only


class LlmKeyRequest(StrictModel):
    api_key: SecretStr
    base_url: str | None = Field(default=None, max_length=300)
    model: str | None = Field(default=None, max_length=200)

    @field_validator("api_key")
    @classmethod
    def _key_shape(cls, value: SecretStr) -> SecretStr:
        if not _API_KEY_RE.match(value.get_secret_value()):
            raise ValueError("invalid api key format")
        return value

    @field_validator("model")
    @classmethod
    def _model_shape(cls, value: str | None) -> str | None:
        if value is not None and not _MODEL_RE.match(value):
            raise ValueError("invalid model id")
        return value

    @field_validator("base_url")
    @classmethod
    def _allowed_host_only(cls, value: str | None) -> str | None:
        """Teams may not choose arbitrary hosts, which would let them aim the server at internal URLs."""
        if value is None:
            return None
        parts = urlsplit(value)
        allowed = {h.lower() for h in get_settings().llm_allowed_hosts}
        valid = (
            parts.scheme == "https"
            and parts.hostname is not None
            and parts.hostname.lower() in allowed
            and parts.username is None
            and parts.port in (None, 443)
            and not parts.query
            and not parts.fragment
        )
        if not valid:
            raise ValueError("base_url is not an allowed provider")
        return value.rstrip("/")


class LlmStatusOut(BaseModel):
    configured: bool
    last4: str | None
    model: str
    source: Literal["team", "dev_fallback", "none"]


class KeyCheckOut(BaseModel):
    ok: bool
    category: str
    message: str
