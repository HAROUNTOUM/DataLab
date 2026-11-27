"""Resolve which LLM endpoint and key to use for a request. Keys never leave this layer."""

from dataclasses import dataclass, field
from typing import Literal

from pydantic import SecretStr

from app.config import Settings
from app.llm.crypto import decrypt_secret
from app.llm.errors import LLMNotConfigured
from app.models import Team

Source = Literal["team", "dev_fallback"]


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    model: str
    api_key: SecretStr = field(repr=False)
    source: Source


def resolve_llm_config(team: Team | None, settings: Settings) -> LLMConfig:
    """Team key first; the shared developer key is allowed only when env == "dev"."""
    if team is not None and team.llm_api_key_ciphertext:
        try:
            key = decrypt_secret(
                team.llm_api_key_ciphertext, settings.key_encryption_secret.get_secret_value()
            )
        except ValueError:
            raise LLMNotConfigured("stored key cannot be decrypted") from None
        return LLMConfig(
            base_url=team.llm_base_url or settings.llm_default_base_url,
            model=team.llm_model or settings.llm_default_model,
            api_key=SecretStr(key),
            source="team",
        )
    if settings.env == "dev" and settings.dev_llm_api_key is not None:
        return LLMConfig(
            base_url=settings.llm_default_base_url,
            model=settings.llm_default_model,
            api_key=settings.dev_llm_api_key,
            source="dev_fallback",
        )
    raise LLMNotConfigured("no API key configured")
