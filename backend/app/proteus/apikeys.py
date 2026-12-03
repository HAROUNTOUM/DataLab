"""API keys for outside dashboards (read-only access to the ranking). Hash only; the plain key is returned once."""

import hashlib
import hmac
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import utcnow
from app.proteus.models import PApiKey

KEY_PREFIX = "plk_"
TOUCH_EVERY = timedelta(minutes=1)


def _hash(raw: str) -> str:
    pepper = get_settings().flag_pepper.encode()
    return hmac.new(pepper, raw.encode(), hashlib.sha256).hexdigest()


def create_key(db: Session, name: str) -> tuple[PApiKey, str]:
    raw = KEY_PREFIX + secrets.token_urlsafe(32)
    row = PApiKey(name=name.strip(), prefix=raw[:8], key_hash=_hash(raw))
    db.add(row)
    db.commit()
    return row, raw


def verify_key(db: Session, raw: str) -> PApiKey | None:
    if not raw or len(raw) > 200:
        return None
    row = db.scalar(select(PApiKey).where(PApiKey.key_hash == _hash(raw)))
    if row is None or row.revoked_at is not None:
        return None
    now = utcnow()
    if row.last_used_at is None or now - _aware(row.last_used_at) > TOUCH_EVERY:
        row.last_used_at = now
        db.commit()
    return row


def revoke_key(db: Session, key_id: int) -> bool:
    row = db.get(PApiKey, key_id)
    if row is None or row.revoked_at is not None:
        return False
    row.revoked_at = utcnow()
    db.commit()
    return True


def _aware(value):
    from datetime import UTC

    return value if value.tzinfo else value.replace(tzinfo=UTC)
