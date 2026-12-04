"""Application settings. Secrets have no defaults, so startup fails fast if they are missing."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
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

    # PROTEUS game (see docs/PROTEUS_PLAN.md)
    message_limit: int = 30
    max_members: int = 3  # players per team
    extra_messages: int = Field(default=5, ge=1, le=50)  # messages a team gets per purchase
    extra_messages_cost: int = Field(default=10, ge=0, le=1000)  # points taken per purchase
    extra_messages_max: int = Field(default=4, ge=0, le=20)  # purchases a team may make (0 turns the feature off)
    hint_costs: str = "10,20"  # points taken for the first and the second hint of a step; "10,20" makes them cost; "0,0" is free
    # Daily break (lunch and prayer) in Algiers time, which is UTC+1 all year. The game is closed to players in between.
    break_enabled: bool = True
    break_start: str = "12:00"
    break_end: str = "13:30"
    yani_gruffness: str = "medium"
    board_public: bool = True

    # Internal model endpoint (any OpenAI-compatible /chat/completions server). Everything is optional except
    # LLM_BASE_URL and LLM_MODEL; with no base URL, Yani answers "unavailable". See backend/.env.example.
    llm_base_url: str = ""
    llm_model: str = ""
    llm_api_key: SecretStr | None = None
    llm_chat_path: str = "/chat/completions"
    llm_auth_header: str = "Authorization"
    llm_auth_scheme: str = "Bearer"  # empty: send the raw key in the header (for example "X-API-Key")
    llm_extra_headers: str = ""  # optional JSON object, for example {"X-Org": "datalab"}
    llm_extra_body: str = ""  # optional JSON object merged into every request, for example {"chat_template_kwargs":{"enable_thinking":false}}
    llm_timeout_seconds: float = 45.0  # per call
    llm_total_timeout_seconds: float = 100.0  # per message, including the one repair retry
    llm_max_concurrency: int = 3  # model calls at once; the others wait (the internal server fails when too many arrive together)
    llm_max_tokens: int = 800
    llm_temperature: float = 0.0
    llm_json_mode: bool = True  # send response_format=json_object; retried without it when the server answers 400
    llm_verify_tls: bool = True  # false only for an internal endpoint with a self-signed certificate

    @field_validator("break_start", "break_end")
    @classmethod
    def _valid_clock(cls, value: str) -> str:
        parts = value.strip().split(":")
        if len(parts) != 2 or not all(p.isdigit() for p in parts) or int(parts[0]) > 23 or int(parts[1]) > 59:
            raise ValueError("BREAK_START and BREAK_END must look like 12:00")
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}"

    @field_validator("hint_costs")
    @classmethod
    def _valid_hint_costs(cls, value: str) -> str:
        parts = [p.strip() for p in value.split(",")]
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            raise ValueError("HINT_COSTS must be two whole numbers separated by a comma, for example 10,20")
        return ",".join(parts)

    @field_validator("llm_base_url")
    @classmethod
    def _clean_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if value and not value.startswith(("http://", "https://")):
            raise ValueError("LLM_BASE_URL must start with http:// or https://")
        return value

    @field_validator("llm_extra_headers", "llm_extra_body")
    @classmethod
    def _valid_json_object(cls, value: str) -> str:
        if value.strip():
            import json

            try:
                parsed = json.loads(value)
            except ValueError as exc:
                raise ValueError("must be a JSON object") from exc
            if not isinstance(parsed, dict):
                raise ValueError("must be a JSON object")
        return value

    @field_validator("llm_api_key")
    @classmethod
    def _blank_key_means_unset(cls, value: SecretStr | None) -> SecretStr | None:
        """`LLM_API_KEY=` in .env is a blank placeholder, not a key."""
        if value is not None and not value.get_secret_value().strip():
            return None
        return value

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_base_url and self.llm_model.strip())

    @field_validator("database_url")
    @classmethod
    def _psycopg_driver(cls, value: str) -> str:
        """Hosts hand out `postgres://` or `postgresql://`; SQLAlchemy needs the psycopg 3 driver named."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix):]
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
