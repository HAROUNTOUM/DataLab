import json
import logging

import httpx
import pytest
from pydantic import SecretStr

from app.llm.redaction import install_redaction, redact
from app.proteus.providers import (
    AllProvidersFailed, call_with_fallback, ensure_dev_keys, pick_model, validate_key,
)
from app.proteus.vault import KeyVault

TR_KEY, GQ_KEY = "tr_live_AAAABBBBCCCCDDDD", "gsk_EEEEFFFFGGGGHHHHIIIIJJJJ"
MSGS = [{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}]


def ok_body(text='{"reply":"ok"}'):
    return {"choices": [{"message": {"content": text}}], "usage": {"prompt_tokens": 11, "completion_tokens": 5}}


def make_vault(session="s1", both=True):
    v = KeyVault()
    v.set(session, "tokenrouter", SecretStr(TR_KEY), "deepseek/x-free")
    if both:
        v.set(session, "groq", SecretStr(GQ_KEY), "llama-3.3-70b-versatile")
    return v


def transport(routes):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        calls.append(host)
        spec = routes[host]
        spec = spec.pop(0) if isinstance(spec, list) else spec
        return httpx.Response(spec[0], json=spec[1]) if isinstance(spec, tuple) else spec(request)

    t = httpx.MockTransport(handler)
    t.calls = calls
    return t


def test_primary_succeeds_and_groq_is_not_touched():
    t = transport({"api.tokenrouter.com": (200, ok_body()), "api.groq.com": (200, ok_body())})
    res = call_with_fallback(make_vault(), "s1", MSGS, transport=t)
    assert res.provider_used == "tokenrouter" and t.calls == ["api.tokenrouter.com"]
    assert res.attempts[0].prompt_tokens == 11


def test_rate_limit_falls_back_to_groq_and_the_key_cools_down():
    v = make_vault()
    t = transport({"api.tokenrouter.com": (429, {}), "api.groq.com": (200, ok_body())})
    res = call_with_fallback(v, "s1", MSGS, transport=t)
    assert res.provider_used == "groq" and [a.category for a in res.attempts] == ["rate_limited", "ok"]
    t2 = transport({"api.tokenrouter.com": (200, ok_body()), "api.groq.com": (200, ok_body())})
    assert call_with_fallback(v, "s1", MSGS, transport=t2).provider_used == "groq"  # cooling key is skipped


def test_dead_key_is_skipped_for_good():
    v = make_vault()
    t = transport({"api.tokenrouter.com": (401, {}), "api.groq.com": [(200, ok_body()), (200, ok_body())]})
    call_with_fallback(v, "s1", MSGS, transport=t)
    call_with_fallback(v, "s1", MSGS, transport=t)
    assert t.calls.count("api.tokenrouter.com") == 1
    assert v.state("s1")["tokenrouter"]["status"] == "dead"


def test_all_fail_raises_without_leaking_keys_or_provider_text():
    t = transport({"api.tokenrouter.com": (500, {"error": TR_KEY}), "api.groq.com": (429, {"error": GQ_KEY})})
    with pytest.raises(AllProvidersFailed) as exc:
        call_with_fallback(make_vault(), "s1", MSGS, transport=t)
    blob = str(exc.value) + repr(exc.value.attempts)
    assert TR_KEY not in blob and GQ_KEY not in blob
    assert {a.category for a in exc.value.attempts} == {"provider_error", "rate_limited"}


def test_invalid_output_gets_one_repair_then_moves_on():
    good = '{"reply":"ok"}'
    accept = lambda text: text.startswith("{")  # noqa: E731
    t = transport({"api.tokenrouter.com": [(200, ok_body("nope")), (200, ok_body(good))], "api.groq.com": (200, ok_body())})
    res = call_with_fallback(make_vault(), "s1", MSGS, accept=accept, transport=t)
    assert res.provider_used == "tokenrouter" and [a.category for a in res.attempts] == ["invalid_output", "ok"]
    t2 = transport({"api.tokenrouter.com": [(200, ok_body("bad")), (200, ok_body("bad"))], "api.groq.com": (200, ok_body(good))})
    assert call_with_fallback(make_vault(), "s1", MSGS, accept=accept, transport=t2).provider_used == "groq"


def test_sessions_never_share_keys_or_health():
    v = make_vault("a")
    v.set("b", "tokenrouter", SecretStr("tr_live_ZZZZZZZZYYYYYYYY"), "m")
    seen = []

    def handler(request):
        seen.append(request.headers["authorization"])
        return httpx.Response(200, json=ok_body())

    call_with_fallback(v, "b", MSGS, transport=httpx.MockTransport(handler))
    assert seen == ["Bearer tr_live_ZZZZZZZZYYYYYYYY"]
    v.mark_failure("a", "tokenrouter", "invalid_key")
    assert v.usable("b", "tokenrouter")


def test_no_connected_key_means_no_call_and_a_failure():
    with pytest.raises(AllProvidersFailed):
        call_with_fallback(KeyVault(), "none", MSGS, transport=transport({}))


def test_vault_never_exposes_keys_and_can_be_purged_and_expires():
    now = {"t": 0.0}
    v = KeyVault(ttl_seconds=10, clock=lambda: now["t"])
    v.set("s", "groq", SecretStr(GQ_KEY), "m")
    assert GQ_KEY not in repr(v) and GQ_KEY not in str(v.state("s")) and GQ_KEY not in repr(v._data)
    now["t"] = 11
    assert v.providers("s") == []
    v.set("s", "groq", SecretStr(GQ_KEY), "m")
    v.purge_session("s")
    assert v.get("s", "groq") is None


def test_stored_keys_are_redacted_from_logs_and_text(caplog):
    install_redaction()
    v = KeyVault()
    secret = "opaque-key-that-has-no-known-shape-123"
    v.set("s", "tokenrouter", SecretStr(secret), "m")
    assert secret not in redact(f"failure while using {secret}")
    logger = logging.getLogger("p-test")
    with caplog.at_level(logging.INFO, logger="p-test"):
        logger.info("calling with %s", secret)
    assert secret not in caplog.text
    v.purge_session("s")
    assert secret in redact(f"after purge {secret}")  # no longer registered


def test_redactor_knows_the_groq_and_google_key_shapes():
    assert "gsk_" not in redact("key gsk_ABCDEFGHIJKLMNOPQRSTUV here")
    assert "AIza" not in redact("key AIzaSyABCDEFGHIJKLMNOPQRSTUVWXYZ here")


def test_pick_model_prefers_free_pro_then_flash_for_tokenrouter_and_known_models_for_groq():
    assert pick_model("tokenrouter", ["a/paid", "deepseek/deepseek-v4-pro-free", "deepseek/deepseek-v4.1-flash-1017-free"]) == "deepseek/deepseek-v4-pro-free"
    assert pick_model("tokenrouter", ["deepseek/deepseek-v4.1-flash-1017-free"]) == "deepseek/deepseek-v4.1-flash-1017-free"
    assert pick_model("tokenrouter", ["paid/only"]) is None
    assert pick_model("groq", ["whisper-large", "llama-3.3-70b-versatile"]) == "llama-3.3-70b-versatile"
    assert pick_model("groq", ["whisper-large", "other-chat"]) == "other-chat"


@pytest.mark.parametrize(
    ("models_status", "chat_status", "category"),
    [(200, 200, "ok"), (401, 200, "invalid_key"), (429, 200, "rate_limited"), (200, 402, "quota_exceeded")],
)
def test_validate_key_returns_only_a_category(models_status, chat_status, category):
    def handler(request):
        if request.url.path.endswith("/models"):
            return httpx.Response(models_status, json={"data": [{"id": "deepseek/deepseek-v4.1-flash-1017-free"}]})
        return httpx.Response(chat_status, json=ok_body())

    r = validate_key("tokenrouter", SecretStr(TR_KEY), transport=httpx.MockTransport(handler))
    assert r.category == category and r.ok == (category == "ok") and TR_KEY not in repr(r)


def test_validate_key_reports_no_free_model_and_unreachable():
    def paid_only(request):
        return httpx.Response(200, json={"data": [{"id": "paid/model"}]})

    assert validate_key("tokenrouter", SecretStr(TR_KEY), transport=httpx.MockTransport(paid_only)).category == "no_free_model"

    def boom(request):
        raise httpx.ConnectError("nope")

    assert validate_key("groq", SecretStr(GQ_KEY), transport=httpx.MockTransport(boom)).category == "unreachable"


def test_dev_shared_mode_fills_the_vault_from_env_keys_and_team_mode_does_not():
    from app.config import get_settings

    base = get_settings()
    dev = base.model_copy(update={"key_mode": "dev_shared", "dev_llm_api_key": SecretStr(TR_KEY), "groq_api_key": SecretStr(GQ_KEY)})
    v = KeyVault()
    ensure_dev_keys(v, "s", dev)
    assert v.providers("s") == ["tokenrouter", "groq"]
    v2 = KeyVault()
    ensure_dev_keys(v2, "s", dev.model_copy(update={"key_mode": "team_memory"}))
    assert v2.providers("s") == []


def test_the_configured_order_decides_which_provider_is_tried_first():
    from app.proteus.providers import call_with_fallback

    seen: list[str] = []

    def handler(request):
        seen.append("groq" if "groq" in str(request.url) else "tokenrouter")
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}], "usage": {}})

    v = KeyVault()
    v.set("s1", "tokenrouter", SecretStr(TR_KEY), "deepseek/deepseek-v4.1-flash-1017-free")
    v.set("s1", "groq", SecretStr(GQ_KEY), "llama-3.3-70b-versatile")
    res = call_with_fallback(v, "s1", [{"role": "user", "content": "hi"}], transport=httpx.MockTransport(handler), order=("groq", "tokenrouter"))
    assert res.provider_used == "groq" and seen == ["groq"]
