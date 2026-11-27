"""Symmetric encryption for team API keys (Fernet; first key encrypts, all keys decrypt)."""

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

LAST_CHARS = 4


def _fernet(secret: str) -> MultiFernet:
    keys = [part.strip() for part in secret.split(",") if part.strip()]
    if not keys:
        raise ValueError("KEY_ENCRYPTION_SECRET must contain at least one Fernet key")
    try:
        return MultiFernet([Fernet(key.encode()) for key in keys])
    except (ValueError, TypeError):
        raise ValueError(
            "KEY_ENCRYPTION_SECRET must be urlsafe-base64 Fernet key(s); "
            "generate with: python -c 'from cryptography.fernet import Fernet; "
            "print(Fernet.generate_key().decode())'"
        ) from None


def validate_secret(secret: str) -> None:
    _fernet(secret)


def encrypt_secret(plaintext: str, secret: str) -> str:
    return _fernet(secret).encrypt(plaintext.encode()).decode()


def decrypt_secret(token: str, secret: str) -> str:
    try:
        return _fernet(secret).decrypt(token.encode()).decode()
    except InvalidToken:
        raise ValueError("Could not decrypt value with the configured key(s)") from None


def last4(value: str) -> str:
    return value[-LAST_CHARS:]
