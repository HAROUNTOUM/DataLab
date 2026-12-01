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
    jwt_ttl_minutes: int = 720  # players stay signed in for the whole event day; they can re-enter with the code
    cors_origins: list[str] = Field(default_factory=list)

    # Comma-separated Fernet keys. The first encrypts; all of them decrypt (key rotation).
    key_encryption_secret: SecretStr

    # LLM provider defaults. Teams supply only their own API key (and optionally a model).
    llm_default_base_url: str = "https://api.tokenrouter.com/v1"
    llm_default_model: str = "deepseek/deepseek-v4.1-flash-1017-free"

    # PROTEUS game (see docs/PROTEUS_PLAN.md)
    message_limit: int = 30
    max_members: int = 6
    key_mode: str = "dev_shared"  # dev_shared: .env keys for every session; team_memory: teams connect their own
    yani_gruffness: str = "medium"
    board_public: bool = True
    groq_api_key: SecretStr | None = None  # dev_shared mode only
    provider_order: str = "tokenrouter,groq"  # first is tried first; for example "groq,tokenrouter" makes Groq primary
    # Developer-only fallback key, used when env == "dev" and a team has no key. Never in prod.
    dev_llm_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("TOKENROUTER_API_KEY", "dev_llm_api_key")
    )

    @field_validator("provider_order")
    @classmethod
    def _known_providers(cls, value: str) -> str:
        names = [n.strip() for n in value.split(",") if n.strip()]
        if not names or any(n not in ("tokenrouter", "groq") for n in names):
            raise ValueError("PROVIDER_ORDER must list tokenrouter and/or groq, comma separated")
        return ",".join(names)

    @field_validator("database_url")
    @classmethod
    def _psycopg_driver(cls, value: str) -> str:
        """Hosts hand out `postgres://` or `postgresql://`; SQLAlchemy needs the psycopg 3 driver named."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix):]
        return value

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
