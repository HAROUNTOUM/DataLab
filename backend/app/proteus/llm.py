"""The model behind Yani: one internal OpenAI-compatible endpoint, configured only through the environment.

There are no per-team keys and no third-party providers. The key (if any) is read from LLM_API_KEY, is registered
with the log redactor, and is never stored, returned or logged."""

import json
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import httpx
from pydantic import BaseModel, ConfigDict

from app.config import Settings
from app.llm.redaction import register_secret

log = logging.getLogger("proteus.llm")
JSON_REPAIR_HINT = "Your last answer was not valid. Return ONLY the JSON object described in the system prompt."
PROVIDER_NAME = "internal"
CONNECT_TIMEOUT_SECONDS = 10.0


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
        super().__init__("the model did not answer")  # categories only, never the server's text
        self.attempts = tuple(attempts)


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


def _client(settings: Settings, transport: httpx.BaseTransport | None) -> httpx.Client:
    # A host that never answers the connection (firewall, allowlist) should fail fast and be told apart from a slow model.
    timeout = httpx.Timeout(settings.llm_timeout_seconds, connect=min(CONNECT_TIMEOUT_SECONDS, settings.llm_timeout_seconds))
    return httpx.Client(timeout=timeout, follow_redirects=False, transport=transport, verify=settings.llm_verify_tls)


def _headers(settings: Settings) -> dict[str, str]:
    headers: dict[str, str] = json.loads(settings.llm_extra_headers) if settings.llm_extra_headers.strip() else {}
    if settings.llm_api_key is not None:
        key = settings.llm_api_key.get_secret_value()
        register_secret(key)
        scheme = settings.llm_auth_scheme.strip()
        headers[settings.llm_auth_header] = f"{scheme} {key}" if scheme else key
    return headers


def _url(settings: Settings) -> str:
    path = settings.llm_chat_path if settings.llm_chat_path.startswith("/") else "/" + settings.llm_chat_path
    if settings.llm_base_url.endswith(path):  # the full endpoint was pasted as the base URL: use it as it is
        return settings.llm_base_url
    return f"{settings.llm_base_url}{path}"


def _chat(client: httpx.Client, settings: Settings, messages: list[dict], *, json_mode: bool | None = None) -> httpx.Response:
    body = {"model": settings.llm_model, "messages": messages, "max_tokens": settings.llm_max_tokens,
            "temperature": settings.llm_temperature}
    if settings.llm_extra_body.strip():
        body.update(json.loads(settings.llm_extra_body))
    use_json = settings.llm_json_mode if json_mode is None else json_mode
    if use_json:
        body["response_format"] = {"type": "json_object"}
    r = client.post(_url(settings), headers=_headers(settings), json=body)
    if r.status_code == 400 and use_json:  # a server without json mode: ask again without it
        body.pop("response_format")
        r = client.post(_url(settings), headers=_headers(settings), json=body)
    return r


def _log_refusal(r: httpx.Response, category: str) -> None:
    # Status and a short, redacted body snippet help an operator fix the endpoint; no key is ever included.
    log.warning("model endpoint answered %s (%s); body=%.160s", r.status_code, category, r.text)


_gate_lock = threading.Lock()
_gates: dict[int, threading.BoundedSemaphore] = {}


def _gate(settings: Settings) -> threading.BoundedSemaphore:
    """At most LLM_MAX_CONCURRENCY calls at once. The internal server garbles its answers when many arrive together,
    so extra messages wait their turn here instead of failing."""
    size = max(1, settings.llm_max_concurrency)
    with _gate_lock:
        return _gates.setdefault(size, threading.BoundedSemaphore(size))


def call_model(
    messages: list[dict],
    settings: Settings,
    *,
    accept: Callable[[str], bool] = lambda text: True,
    transport: httpx.BaseTransport | None = None,
    clock=time.monotonic,
) -> FallbackResult:
    """Ask the internal model. One repair retry when the answer is not acceptable. Raises AllProvidersFailed."""
    if not settings.llm_configured:
        raise AllProvidersFailed([ProviderAttempt(provider=PROVIDER_NAME, category="not_configured", latency_ms=0)])
    attempts: list[ProviderAttempt] = []
    started = clock()
    convo = list(messages)
    with _client(settings, transport) as client:
        for repair in (False, True):
            if clock() - started > settings.llm_total_timeout_seconds:
                break
            t0 = clock()
            try:
                # Some servers' JSON mode produces broken output; the repair retry asks again without it.
                with _gate(settings):
                    r = _chat(client, settings, convo, json_mode=settings.llm_json_mode and not repair)
            except httpx.ConnectTimeout:
                attempts.append(ProviderAttempt(provider=PROVIDER_NAME, category="connect_timeout", latency_ms=int((clock() - t0) * 1000)))
                break
            except httpx.TimeoutException:
                attempts.append(ProviderAttempt(provider=PROVIDER_NAME, category="timeout", latency_ms=int((clock() - t0) * 1000)))
                break
            except httpx.HTTPError:
                attempts.append(ProviderAttempt(provider=PROVIDER_NAME, category="unreachable", latency_ms=int((clock() - t0) * 1000)))
                break
            latency = int((clock() - t0) * 1000)
            if r.status_code != 200:
                category = classify_status(r.status_code)
                _log_refusal(r, category)
                attempts.append(ProviderAttempt(provider=PROVIDER_NAME, category=category, latency_ms=latency))
                break
            try:
                data = r.json()
                text = (data.get("choices") or [{}])[0].get("message", {}).get("content") or ""
                usage = data.get("usage") or {}
            except (ValueError, AttributeError):
                attempts.append(ProviderAttempt(provider=PROVIDER_NAME, category="invalid_output", latency_ms=latency))
                break
            ok = accept(text)
            attempts.append(ProviderAttempt(
                provider=PROVIDER_NAME, category="ok" if ok else "invalid_output", latency_ms=latency,
                prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens")))
            if ok:
                return FallbackResult(text=text, provider_used=PROVIDER_NAME, attempts=tuple(attempts))
            if not repair:
                convo = [*convo, {"role": "assistant", "content": text}, {"role": "user", "content": JSON_REPAIR_HINT}]
    raise AllProvidersFailed(attempts)


@dataclass(frozen=True)
class ModelCheck:
    ok: bool
    category: str
    latency_ms: int = 0


def check_model(settings: Settings, *, transport: httpx.BaseTransport | None = None) -> ModelCheck:
    """One tiny call for the organizer's "test the model" button. Returns a category, never any server text."""
    if not settings.llm_configured:
        return ModelCheck(False, "not_configured")
    t0 = time.monotonic()
    try:
        with _client(settings, transport) as client:
            body = {"model": settings.llm_model, "max_tokens": 1, "messages": [{"role": "user", "content": "ping"}]}
            r = client.post(_url(settings), headers=_headers(settings), json=body)
    except httpx.ConnectTimeout:
        return ModelCheck(False, "connect_timeout")
    except httpx.TimeoutException:
        return ModelCheck(False, "timeout")
    except httpx.HTTPError:
        return ModelCheck(False, "unreachable")
    latency = int((time.monotonic() - t0) * 1000)
    if r.status_code != 200:
        _log_refusal(r, classify_status(r.status_code))
        return ModelCheck(False, classify_status(r.status_code), latency)
    return ModelCheck(True, "ok", latency)
