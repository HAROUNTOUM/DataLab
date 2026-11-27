"""Application settings. Secrets have no defaults, so startup fails fast if they are missing."""

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_LENGTH = 32
# Resolved from this file, so the server finds backend/.env whatever the working directory is.
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore", populate_by_name=True)

    env: str = "dev"
    database_url: str
    jwt_secret: str = Field(min_length=MIN_SECRET_LENGTH)
    flag_pepper: str = Field(min_length=MIN_SECRET_LENGTH)
    jwt_issuer: str = "hepatoscan"
    jwt_audience: str = "hepatoscan-participants"
    jwt_ttl_minutes: int = 120
    cors_origins: list[str] = Field(default_factory=list)

    # Comma-separated Fernet keys. The first encrypts; all of them decrypt (key rotation).
    key_encryption_secret: SecretStr

    # LLM provider defaults. Teams supply only their own API key (and optionally a model).
    llm_default_base_url: str = "https://api.tokenrouter.com/v1"
    llm_default_model: str = "deepseek/deepseek-v4.1-flash-1017-free"
    # Teams may only point at these hosts, which prevents server-side request forgery.
    llm_allowed_hosts: list[str] = Field(default_factory=lambda: ["api.tokenrouter.com"])
    llm_timeout_seconds: float = 90.0
    # Extra LLM call per question/observation turn; set false to save quota on free tiers.
    memory_extraction_enabled: bool = True
    conversation_retention_days: int = 90
    # Developer-only fallback key, used when env == "dev" and a team has no key. Never in prod.
    dev_llm_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("TOKENROUTER_API_KEY", "dev_llm_api_key")
    )

    @field_validator("dev_llm_api_key")
    @classmethod
    def _blank_dev_key_means_unset(cls, value: SecretStr | None) -> SecretStr | None:
        """`TOKENROUTER_API_KEY=` in .env is a blank placeholder, not a key."""
        if value is not None and not value.get_secret_value().strip():
            return None
        return value

    @field_validator("key_encryption_secret")
    @classmethod
    def _valid_fernet_keys(cls, value: SecretStr) -> SecretStr:
        from app.llm.crypto import validate_secret

        validate_secret(value.get_secret_value())
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
