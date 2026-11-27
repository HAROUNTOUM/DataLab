"""Calls to the OpenAI-compatible provider. Error text is categorized, never copied from the provider."""

from dataclasses import dataclass
from typing import Literal

import httpx
from langchain_openai import ChatOpenAI

from app.config import get_settings
from app.llm.config import LLMConfig

Category = Literal[
    "ok",
    "invalid_key",
    "quota_exceeded",
    "rate_limited",
    "model_not_found",
    "bad_request",
    "timeout",
    "provider_unavailable",
]

MESSAGES: dict[str, str] = {
    "ok": "The API key works.",
    "invalid_key": "The provider rejected this API key.",
    "quota_exceeded": "The provider reports this key has no remaining credit or quota.",
    "rate_limited": "The provider is rate limiting this key. Try again shortly.",
    "model_not_found": "The provider does not recognize the configured model.",
    "bad_request": "The provider rejected the test request.",
    "timeout": "The provider did not answer in time.",
    "provider_unavailable": "The provider could not be reached or returned an error.",
}

_STATUS_CATEGORY: dict[int, Category] = {
    400: "bad_request",
    401: "invalid_key",
    402: "quota_exceeded",
    403: "invalid_key",
    404: "model_not_found",
    429: "rate_limited",
}


@dataclass(frozen=True)
class KeyCheckResult:
    ok: bool
    category: Category
    message: str


def _result(category: Category) -> KeyCheckResult:
    return KeyCheckResult(ok=category == "ok", category=category, message=MESSAGES[category])


def classify_status(status_code: int) -> Category:
    if 200 <= status_code < 300:
        return "ok"
    if status_code in _STATUS_CATEGORY:
        return _STATUS_CATEGORY[status_code]
    return "provider_unavailable"


def classify_exception(exc: BaseException) -> Category:
    """Map any SDK/network exception to a category without exposing its message."""
    status = getattr(exc, "status_code", None)
    if isinstance(status, int):
        category = classify_status(status)
        return "provider_unavailable" if category == "ok" else category
    if isinstance(exc, httpx.TimeoutException) or "timeout" in type(exc).__name__.lower():
        return "timeout"
    return "provider_unavailable"


def _default_client() -> httpx.Client:
    # Redirects are never followed: a redirect could carry the bearer token to another host.
    return httpx.Client(timeout=get_settings().llm_timeout_seconds, follow_redirects=False)


def check_key(config: LLMConfig, *, client: httpx.Client | None = None) -> KeyCheckResult:
    """Send one 1-token completion to prove the key, endpoint and model work together."""
    owns_client = client is None
    http = client or _default_client()
    try:
        response = http.post(
            f"{config.base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {config.api_key.get_secret_value()}"},
            json={
                "model": config.model,
                "messages": [{"role": "user", "content": "ping"}],
                "max_tokens": 1,
            },
        )
        return _result(classify_status(response.status_code))
    except httpx.TimeoutException:
        return _result("timeout")
    except httpx.HTTPError:
        return _result("provider_unavailable")
    finally:
        if owns_client:
            http.close()


DEFAULT_MAX_TOKENS = 1500  # reasoning models spend completion tokens thinking before they answer


def build_chat_model(
    config: LLMConfig, *, max_tokens: int = DEFAULT_MAX_TOKENS, timeout: float | None = None
) -> ChatOpenAI:
    """LangChain chat model for the NEXUS graph."""
    return ChatOpenAI(
        base_url=config.base_url,
        api_key=config.api_key,
        model=config.model,
        timeout=timeout or get_settings().llm_timeout_seconds,
        max_retries=1,
        max_tokens=max_tokens,
        temperature=0.4,
    )
