"""Provider chain over the in-memory vault: TokenRouter first, Groq as fallback, free models only."""

import hashlib
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx
from pydantic import BaseModel, ConfigDict, SecretStr

from app.config import Settings
from app.proteus.vault import KeyVault

ORDER = ("tokenrouter", "groq")
PER_ATTEMPT_TIMEOUT = 45.0
TOTAL_CAP_SECONDS = 100.0
JSON_REPAIR_HINT = "Your last answer was not valid. Return ONLY the JSON object described in the system prompt."


class ProviderConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    base_url: str
    preferred_models: tuple[str, ...]
    max_tokens: int


PROVIDERS: dict[str, ProviderConfig] = {
    "tokenrouter": ProviderConfig(name="tokenrouter", base_url="https://api.tokenrouter.com/v1",
                                  preferred_models=("deepseek/deepseek-v4.1-flash-1017-free",), max_tokens=800),
    "groq": ProviderConfig(name="groq", base_url="https://api.groq.com/openai/v1",
                           preferred_models=("llama-3.3-70b-versatile", "llama-3.1-8b-instant", "openai/gpt-oss-20b"),
                           max_tokens=500),
}


class ProviderAttempt(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    provider: str
    category: str
    latency_ms: int
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class FallbackResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    provider_used: str
    attempts: tuple[ProviderAttempt, ...]


class AllProvidersFailed(Exception):
    def __init__(self, attempts: list[ProviderAttempt]) -> None:
        super().__init__("all providers failed")  # category list only, never provider text
        self.attempts = tuple(attempts)

log = logging.getLogger("proteus.providers")


def classify_status(status: int) -> str:
    if status in (401, 403):
        return "invalid_key"
    if status == 402:
        return "quota_exceeded"
    if status == 429:
        return "rate_limited"
    if status >= 500:
        return "provider_error"
    return "bad_request"


def _client(transport: httpx.BaseTransport | None) -> httpx.Client:
    return httpx.Client(timeout=PER_ATTEMPT_TIMEOUT, follow_redirects=False, transport=transport)


def _headers(key: SecretStr) -> dict[str, str]:
    return {"Authorization": f"Bearer {key.get_secret_value()}"}


@dataclass(frozen=True)
class KeyCheck:
    ok: bool
    category: str
    model: str = ""


def pick_model(provider: str, listed: list[str]) -> str | None:
    cfg = PROVIDERS[provider]
    if provider == "tokenrouter":
        free = [m for m in listed if "free" in m.lower()]
        pro = [m for m in free if "pro" in m.lower()]
        return (pro or [m for m in cfg.preferred_models if m in free] or free or [None])[0]
    for preferred in cfg.preferred_models:
        if preferred in listed:
            return preferred
    chat = [m for m in listed if not any(t in m.lower() for t in ("whisper", "guard", "tts", "embed"))]
    return chat[0] if chat else None


def validate_key(provider: str, key: SecretStr, *, transport: httpx.BaseTransport | None = None) -> KeyCheck:
    """Model-list read plus a one-token call. Returns only a category and the chosen model, never the key."""
    cfg = PROVIDERS[provider]
    try:
        with _client(transport) as client:
            r = client.get(f"{cfg.base_url}/models", headers=_headers(key))
            if r.status_code != 200:
                return KeyCheck(False, classify_status(r.status_code))
            listed = [m.get("id", "") for m in r.json().get("data", [])]
            model = pick_model(provider, listed)
            if model is None:
                return KeyCheck(False, "no_free_model")
            r = client.post(f"{cfg.base_url}/chat/completions", headers=_headers(key),
                            json={"model": model, "max_tokens": 1, "messages": [{"role": "user", "content": "ping"}]})
            return KeyCheck(r.status_code == 200, "ok" if r.status_code == 200 else classify_status(r.status_code), model)
    except httpx.TimeoutException:
        return KeyCheck(False, "timeout")
    except (httpx.HTTPError, ValueError):
        return KeyCheck(False, "unreachable")


def ensure_dev_keys(vault: KeyVault, session_id: str, settings: Settings) -> None:
    """dev_shared mode: use the developer's .env keys for every session (the key screen is hidden)."""
    if settings.key_mode != "dev_shared":
        return
    if not vault.providers(session_id):
        if settings.dev_llm_api_key is not None:
            vault.set(session_id, "tokenrouter", settings.dev_llm_api_key, settings.llm_default_model)
        if settings.groq_api_key is not None and settings.groq_api_key.get_secret_value().strip():
            vault.set(session_id, "groq", settings.groq_api_key, PROVIDERS["groq"].preferred_models[0])


def _chat(client: httpx.Client, provider: str, key: SecretStr, model: str, messages: list[dict]):
    cfg = PROVIDERS[provider]
    body = {"model": model, "messages": messages, "max_tokens": cfg.max_tokens, "temperature": 0,
            "response_format": {"type": "json_object"}}
    r = client.post(f"{cfg.base_url}/chat/completions", headers=_headers(key), json=body)
    if r.status_code == 400:  # provider without json mode: ask again without it
        body.pop("response_format")
        r = client.post(f"{cfg.base_url}/chat/completions", headers=_headers(key), json=body)
    return r


def call_with_fallback(
    vault: KeyVault,
    session_id: str,
    messages: list[dict],
    *,
    accept: Callable[[str], bool] = lambda text: True,
    transport: httpx.BaseTransport | None = None,
    clock=time.monotonic,
    order: tuple[str, ...] = ORDER,
) -> FallbackResult:
    attempts: list[ProviderAttempt] = []
    started = clock()
    with _client(transport) as client:
        for provider in order:
            if clock() - started > TOTAL_CAP_SECONDS:
                break
            if not vault.usable(session_id, provider):
                continue
            got = vault.get(session_id, provider)
            if got is None:
                continue
            key, model = got
            convo = list(messages)
            for repair in (False, True):
                t0 = clock()
                try:
                    r = _chat(client, provider, key, model, convo)
                except httpx.TimeoutException:
                    attempts.append(ProviderAttempt(provider=provider, category="timeout", latency_ms=int((clock() - t0) * 1000)))
                    vault.mark_failure(session_id, provider, "timeout")
                    break
                except httpx.HTTPError:
                    attempts.append(ProviderAttempt(provider=provider, category="provider_error", latency_ms=int((clock() - t0) * 1000)))
                    vault.mark_failure(session_id, provider, "provider_error")
                    break
                latency = int((clock() - t0) * 1000)
                if r.status_code != 200:
                    category = classify_status(r.status_code)
                    raw = key.get_secret_value()
                    log.warning("provider %s answered %s (%s); key length=%d fingerprint=%s; body=%.160s", provider, r.status_code,
                                category, len(raw), hashlib.sha256(raw.encode()).hexdigest()[:6], r.text.replace(raw, "[key]"))
                    attempts.append(ProviderAttempt(provider=provider, category=category, latency_ms=latency))
                    vault.mark_failure(session_id, provider, category)
                    break
                data = r.json()
                text = (data.get("choices") or [{}])[0].get("message", {}).get("content") or ""
                usage = data.get("usage") or {}
                ok = accept(text)
                attempts.append(ProviderAttempt(
                    provider=provider, category="ok" if ok else "invalid_output", latency_ms=latency,
                    prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens")))
                if ok:
                    vault.mark_ok(session_id, provider)
                    return FallbackResult(text=text, provider_used=provider, attempts=tuple(attempts))
                if not repair:
                    convo = [*convo, {"role": "assistant", "content": text}, {"role": "user", "content": JSON_REPAIR_HINT}]
    raise AllProvidersFailed(attempts)
