import pytest
from cryptography.fernet import Fernet

from app.llm.crypto import decrypt_secret, encrypt_secret, last4, validate_secret


def _key() -> str:
    return Fernet.generate_key().decode()


def test_roundtrip_and_ciphertext_hides_plaintext():
    secret = _key()
    token = encrypt_secret("sk-live-abcdef123456", secret)
    assert "sk-live" not in token and "abcdef" not in token
    assert decrypt_secret(token, secret) == "sk-live-abcdef123456"


def test_encryption_is_randomized():
    secret = _key()
    assert encrypt_secret("same", secret) != encrypt_secret("same", secret)


def test_wrong_key_cannot_decrypt():
    token = encrypt_secret("value", _key())
    with pytest.raises(ValueError):
        decrypt_secret(token, _key())


def test_rotation_new_key_encrypts_old_key_still_decrypts():
    old, new = _key(), _key()
    token_old = encrypt_secret("value", old)
    rotated = f"{new},{old}"
    assert decrypt_secret(token_old, rotated) == "value"
    token_new = encrypt_secret("value2", rotated)
    assert decrypt_secret(token_new, new) == "value2"


def test_invalid_secret_rejected():
    with pytest.raises(ValueError):
        validate_secret("not-a-fernet-key")
    with pytest.raises(ValueError):
        validate_secret("")


def test_last4():
    assert last4("abcdefghij") == "ghij"
    assert last4("ab") == "ab"
