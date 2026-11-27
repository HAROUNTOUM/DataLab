import pytest
from pydantic import SecretStr

from app.config import Settings
from app.llm.config import resolve_llm_config
from app.llm.crypto import encrypt_secret
from app.llm.errors import LLMNotConfigured
from app.models import Team
from tests.conftest import PEPPER

FERNET = "KhpNXpPZ0gM2c7a0xJt4a6oP3sQm1m6c0R0o3yJQ7k8="


def _settings(**overrides) -> Settings:
    base = dict(
        env="test",
        database_url="sqlite://",
        jwt_secret="j" * 32,
        flag_pepper=PEPPER,
        key_encryption_secret=SecretStr(FERNET),
    )
    base.update(overrides)
    return Settings(**base)


def _team(db, name, api_key=None, model=None):
    team = Team(name=name, llm_model=model)
    if api_key:
        team.llm_api_key_ciphertext = encrypt_secret(api_key, FERNET)
        team.llm_key_last4 = api_key[-4:]
    db.add(team)
    db.commit()
    return team


def test_team_key_is_used_with_defaults(db):
    cfg = resolve_llm_config(_team(db, "A", "key-AAAA1111"), _settings())
    assert cfg.api_key.get_secret_value() == "key-AAAA1111"
    assert cfg.base_url == "https://api.tokenrouter.com/v1"
    assert cfg.model == "deepseek/deepseek-v4.1-flash-1017-free"
    assert cfg.source == "team"


def test_team_model_override(db):
    cfg = resolve_llm_config(_team(db, "A", "key-AAAA1111", "some/model"), _settings())
    assert cfg.model == "some/model"


def test_each_team_gets_only_its_own_key(db):
    a = _team(db, "A", "key-AAAA1111")
    b = _team(db, "B", "key-BBBB2222")
    s = _settings()
    assert resolve_llm_config(a, s).api_key.get_secret_value() == "key-AAAA1111"
    assert resolve_llm_config(b, s).api_key.get_secret_value() == "key-BBBB2222"


def test_missing_key_raises(db):
    with pytest.raises(LLMNotConfigured):
        resolve_llm_config(_team(db, "A"), _settings())


def test_no_team_raises(db):
    with pytest.raises(LLMNotConfigured):
        resolve_llm_config(None, _settings())


def test_dev_fallback_only_in_dev(db):
    dev = _settings(env="dev", dev_llm_api_key=SecretStr("dev-key-1234"))
    cfg = resolve_llm_config(_team(db, "A"), dev)
    assert cfg.source == "dev_fallback" and cfg.api_key.get_secret_value() == "dev-key-1234"
    assert resolve_llm_config(None, dev).source == "dev_fallback"

    for env in ("prod", "test"):
        with pytest.raises(LLMNotConfigured):
            resolve_llm_config(_team(db, f"T-{env}"), _settings(env=env, dev_llm_api_key=SecretStr("x" * 8)))


def test_team_key_wins_over_dev_fallback(db):
    dev = _settings(env="dev", dev_llm_api_key=SecretStr("dev-key-1234"))
    assert resolve_llm_config(_team(db, "A", "key-AAAA1111"), dev).source == "team"


def test_config_repr_never_contains_key(db):
    cfg = resolve_llm_config(_team(db, "A", "key-AAAA1111"), _settings())
    assert "key-AAAA1111" not in repr(cfg) and "key-AAAA1111" not in str(cfg)


def test_settings_reject_bad_encryption_secret():
    with pytest.raises(ValueError):
        _settings(key_encryption_secret=SecretStr("nope"))


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_dev_key_is_treated_as_not_configured(db, blank):
    """The .env template ships TOKENROUTER_API_KEY= (blank); that must not look like a real key."""
    dev = _settings(env="dev", dev_llm_api_key=SecretStr(blank))
    with pytest.raises(LLMNotConfigured):
        resolve_llm_config(None, dev)
    with pytest.raises(LLMNotConfigured):
        resolve_llm_config(_team(db, "A"), dev)


def test_blank_env_var_loads_as_no_key(monkeypatch):
    monkeypatch.setenv("TOKENROUTER_API_KEY", "")
    assert _settings(env="dev").dev_llm_api_key is None
