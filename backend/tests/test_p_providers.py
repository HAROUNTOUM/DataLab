import json
import logging

import httpx
import pytest
from pydantic import SecretStr

from app.config import get_settings
from app.llm.redaction import install_redaction, redact
from app.proteus.llm import AllProvidersFailed, call_model, check_model, classify_status

KEY = "llm_live_AAAABBBBCCCCDDDD"
MSGS = [{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}]


def cfg(**over):
    base = {"llm_base_url": "https://llm.internal.test/v1", "llm_model": "yani-1", "llm_api_key": SecretStr(KEY), "llm_json_mode": True,
            "llm_chat_path": "/chat/completions", "llm_auth_header": "Authorization", "llm_auth_scheme": "Bearer", "llm_extra_headers": "", "llm_extra_body": ""}
    return get_settings().model_copy(update={**base, **over})


def ok_body(text='{"reply":"ok"}'):
    return {"choices": [{"message": {"content": text}}], "usage": {"prompt_tokens": 11, "completion_tokens": 5}}


def mock(*responses):
    """A transport that answers with each response in turn and records the requests."""
    queue = list(responses)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        spec = queue.pop(0) if len(queue) > 1 else queue[0]
        return httpx.Response(spec[0], json=spec[1])

    t = httpx.MockTransport(handler)
    t.seen = seen
    return t


def test_calls_the_configured_endpoint_with_the_bearer_key_and_json_mode():
    t = mock((200, ok_body()))
    res = call_model(MSGS, cfg(), transport=t)
    req = t.seen[0]
    body = json.loads(req.content)
    assert str(req.url) == "https://llm.internal.test/v1/chat/completions"
    assert req.headers["authorization"] == f"Bearer {KEY}"
    assert body["model"] == "yani-1" and body["response_format"] == {"type": "json_object"} and body["temperature"] == 0
    assert res.provider_used == "internal" and res.attempts[0].prompt_tokens == 11


def test_a_custom_path_header_scheme_and_extra_headers():
    t = mock((200, ok_body()))
    settings = cfg(llm_chat_path="generate", llm_auth_header="X-API-Key", llm_auth_scheme="",
                   llm_extra_headers='{"X-Org": "datalab"}')
    call_model(MSGS, settings, transport=t)
    req = t.seen[0]
    assert str(req.url) == "https://llm.internal.test/v1/generate"
    assert req.headers["x-api-key"] == KEY and req.headers["x-org"] == "datalab" and "authorization" not in req.headers


def test_a_full_endpoint_pasted_as_the_base_url_is_not_extended_twice():
    t = mock((200, ok_body()))
    call_model(MSGS, cfg(llm_base_url="https://llm.internal.test/v1/chat/completions"), transport=t)
    assert str(t.seen[0].url) == "https://llm.internal.test/v1/chat/completions"


def test_no_key_means_no_auth_header():
    t = mock((200, ok_body()))
    call_model(MSGS, cfg(llm_api_key=None), transport=t)
    assert "authorization" not in t.seen[0].headers


def test_a_server_without_json_mode_is_asked_again_without_it():
    t = mock((400, {}), (200, ok_body()))
    assert call_model(MSGS, cfg(), transport=t).text
    assert "response_format" in json.loads(t.seen[0].content) and "response_format" not in json.loads(t.seen[1].content)


def test_the_repair_retry_drops_json_mode_for_servers_whose_json_mode_is_broken():
    t = mock((200, ok_body('{"{"reply": "x"}')), (200, ok_body('{"reply": "x"}')))
    res = call_model(MSGS, cfg(), accept=lambda text: text.count('"{"') == 0, transport=t)
    assert res.text == '{"reply": "x"}'
    assert "response_format" in json.loads(t.seen[0].content) and "response_format" not in json.loads(t.seen[1].content)


def test_json_mode_can_be_turned_off():
    t = mock((200, ok_body()))
    call_model(MSGS, cfg(llm_json_mode=False), transport=t)
    assert "response_format" not in json.loads(t.seen[0].content)


def test_one_repair_retry_then_failure():
    t = mock((200, ok_body("not json")), (200, ok_body("still not")))
    with pytest.raises(AllProvidersFailed) as exc:
        call_model(MSGS, cfg(), accept=lambda text: text.startswith("{"), transport=t)
    assert [a.category for a in exc.value.attempts] == ["invalid_output", "invalid_output"] and len(t.seen) == 2
    assert "Return ONLY the JSON" in json.loads(t.seen[1].content)["messages"][-1]["content"]
    t2 = mock((200, ok_body("not json")), (200, ok_body('{"reply":"fixed"}')))
    assert call_model(MSGS, cfg(), accept=lambda text: text.startswith("{"), transport=t2).text == '{"reply":"fixed"}'


@pytest.mark.parametrize("status,category", [(401, "invalid_key"), (403, "invalid_key"), (402, "quota_exceeded"),
                                              (429, "rate_limited"), (503, "provider_error"), (404, "bad_request")])
def test_refusals_are_categorised(status, category):
    assert classify_status(status) == category
    with pytest.raises(AllProvidersFailed) as exc:
        call_model(MSGS, cfg(), transport=mock((status, {"error": "no"})))
    assert [a.category for a in exc.value.attempts] == [category]


def test_timeouts_and_network_errors_are_categorised():
    def boom(request):
        raise httpx.ConnectTimeout("slow")

    with pytest.raises(AllProvidersFailed) as exc:
        call_model(MSGS, cfg(), transport=httpx.MockTransport(boom))
    assert exc.value.attempts[0].category == "connect_timeout"  # the host never answered the connection

    def slow(request):
        raise httpx.ReadTimeout("thinking")

    with pytest.raises(AllProvidersFailed) as exc:
        call_model(MSGS, cfg(), transport=httpx.MockTransport(slow))
    assert exc.value.attempts[0].category == "timeout"  # the host answered but the model was too slow
    assert check_model(cfg(), transport=httpx.MockTransport(boom)).category == "connect_timeout"

    def down(request):
        raise httpx.ConnectError("down")

    with pytest.raises(AllProvidersFailed) as exc:
        call_model(MSGS, cfg(), transport=httpx.MockTransport(down))
    assert exc.value.attempts[0].category == "unreachable"


def test_an_unconfigured_model_never_calls_out():
    t = mock((200, ok_body()))
    with pytest.raises(AllProvidersFailed) as exc:
        call_model(MSGS, cfg(llm_base_url=""), transport=t)
    assert exc.value.attempts[0].category == "not_configured" and t.seen == []


def test_the_model_check_reports_only_a_category():
    assert check_model(cfg(), transport=mock((200, ok_body()))).ok
    bad = check_model(cfg(), transport=mock((401, {"error": KEY})))
    assert not bad.ok and bad.category == "invalid_key"
    assert check_model(cfg(llm_model=""), transport=mock((200, ok_body()))).category == "not_configured"


def test_the_key_never_reaches_the_logs(caplog):
    install_redaction()
    with caplog.at_level(logging.WARNING, logger="proteus.llm"):
        with pytest.raises(AllProvidersFailed):
            call_model(MSGS, cfg(), transport=mock((403, {"error": f"bad key {KEY}"})))
    assert KEY not in caplog.text and KEY not in redact(f"after {KEY}")


def test_settings_validate_the_endpoint_inputs():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        get_settings().__class__(**{**get_settings().model_dump(), "llm_base_url": "ftp://x"})
    with pytest.raises(ValidationError):
        get_settings().__class__(**{**get_settings().model_dump(), "llm_extra_headers": "[1]"})
    assert cfg(llm_base_url="https://x.test/v1/").llm_base_url == "https://x.test/v1/"  # model_copy skips validators


def test_extra_body_is_merged_into_every_request():
    t = mock((200, ok_body()))
    call_model(MSGS, cfg(llm_extra_body='{"chat_template_kwargs": {"enable_thinking": false}}'), transport=t)
    assert json.loads(t.seen[0].content)["chat_template_kwargs"] == {"enable_thinking": False}
