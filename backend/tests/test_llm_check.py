import httpx
import pytest
from pydantic import SecretStr

from app.llm.client import check_key
from app.llm.config import LLMConfig

SECRET = "sk-super-secret-9999"


def _cfg() -> LLMConfig:
    return LLMConfig(
        base_url="https://api.tokenrouter.com/v1",
        model="deepseek/deepseek-v4.1-flash-1017-free",
        api_key=SecretStr(SECRET),
        source="team",
    )


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_success_sends_bearer_to_chat_completions_with_one_token():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = request.content.decode()
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    result = check_key(_cfg(), client=_client(handler))
    assert result.ok and result.category == "ok"
    assert seen["url"] == "https://api.tokenrouter.com/v1/chat/completions"
    assert seen["auth"] == f"Bearer {SECRET}"
    assert '"max_tokens":1' in seen["body"].replace(" ", "")


@pytest.mark.parametrize(
    ("status", "category"),
    [
        (401, "invalid_key"),
        (403, "invalid_key"),
        (402, "quota_exceeded"),
        (429, "rate_limited"),
        (500, "provider_unavailable"),
        (503, "provider_unavailable"),
        (404, "model_not_found"),
        (400, "bad_request"),
    ],
)
def test_error_statuses_are_categorized_without_leaking_key(status, category):
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(status, text=f"provider says no, key was {SECRET}")

    result = check_key(_cfg(), client=_client(handler))
    assert not result.ok and result.category == category
    assert SECRET not in result.message and SECRET not in repr(result)


def test_timeout_and_network_errors():
    def timeout(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=None)

    def down(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"cannot reach with {SECRET}", request=None)

    assert check_key(_cfg(), client=_client(timeout)).category == "timeout"
    r = check_key(_cfg(), client=_client(down))
    assert r.category == "provider_unavailable" and SECRET not in r.message


def test_redirects_are_not_followed():
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://evil.example/steal"})

    result = check_key(_cfg(), client=_client(handler))
    assert not result.ok and result.category == "provider_unavailable"


def test_build_chat_model_uses_config_without_network():
    from app.llm.client import build_chat_model

    model = build_chat_model(_cfg())
    assert model.model_name == "deepseek/deepseek-v4.1-flash-1017-free"
    assert "tokenrouter.com" in str(model.openai_api_base)
    assert SECRET not in repr(model) and SECRET not in str(model)


def test_token_budgets_leave_room_for_a_reasoning_model():
    """The free model spends completion tokens on hidden reasoning; 900 left no room for the answer."""
    from app.api.audit import ASSESSMENT_MAX_TOKENS
    from app.llm.client import build_chat_model

    assert build_chat_model(_cfg()).max_tokens >= 1500
    assert ASSESSMENT_MAX_TOKENS >= 4000


def test_audit_assessment_gets_a_long_timeout():
    from app.api.audit import ASSESSMENT_TIMEOUT_SECONDS
    from app.config import get_settings

    assert ASSESSMENT_TIMEOUT_SECONDS >= 120
    assert get_settings().llm_timeout_seconds >= 90
