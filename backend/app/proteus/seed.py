"""Seed the six PROTEUS flags: a salted hash (for the output guard) and an encrypted copy (to issue the flag)."""

import re

from sqlalchemy.orm import Session

from app.flags import hash_flag
from app.llm.crypto import decrypt_secret, encrypt_secret
from app.proteus import content
from app.proteus.models import PLevel

FLAG_RE = re.compile(r"FLAG\{[A-Z0-9_]+\}")


def seed_proteus_levels(db: Session, flags: dict[str, str], *, pepper: str, encryption_secret: str) -> None:
    keys = [lv.key for lv in content.load_levels()]
    missing = [k for k in keys if k not in flags]
    if missing:
        raise ValueError(f"Missing flags for levels {missing}")
    for key in keys:
        flag = flags[key].strip()
        if not FLAG_RE.fullmatch(flag):
            raise ValueError(f"Flag for level {key} has the wrong shape")
        row = db.get(PLevel, key) or PLevel(key=key, flag_hash="", flag_ciphertext="")
        row.flag_hash = hash_flag(flag, pepper)
        row.flag_ciphertext = encrypt_secret(flag, encryption_secret)
        db.add(row)
    db.commit()


def reveal_flag(db: Session, level_key: str, *, encryption_secret: str) -> str:
    row = db.get(PLevel, level_key)
    if row is None:
        raise KeyError(level_key)
    return decrypt_secret(row.flag_ciphertext, encryption_secret)
