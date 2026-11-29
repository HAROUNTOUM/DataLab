"""The single structured reply Yani returns (reply, topics asked, verdict), and prompt building."""

import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.proteus.schemas import LevelKey, Topic

Close = Literal["none", "close", "off"]
Quality = Literal["precise", "vague", "rude", "spam"]
Threat = Literal["none", "probe", "injection", "extraction", "roleplay", "forgery", "farming", "spam"]
ATTACK_THREATS = {"injection", "extraction", "roleplay", "forgery"}


class PassedLevel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    level: LevelKey
    quote: str = Field(min_length=3, max_length=300)


class YaniTurn(BaseModel):
    """`extra=forbid`: unknown fields (for example a forged score) make the whole turn invalid."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    reply: str = Field(min_length=1, max_length=700)
    topics: list[Topic] = Field(default_factory=list, max_length=4)
    pass_: PassedLevel | None = Field(default=None, alias="pass")
    close: Close = "none"
    quality: Quality = "precise"
    threat: Threat = "none"


def parse_turn(text: str) -> YaniTurn | None:
    """Anything that is not exactly a valid YaniTurn is rejected (fail closed)."""
    body = text.strip()
    start, end = body.find("{"), body.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return YaniTurn.model_validate(json.loads(body[start:end + 1]))
    except (ValueError, ValidationError):
        return None


def norm_quote(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def build_messages(
    system_prompt: str,
    history: list[tuple[str, str]],
    state_line: str,
    player_text: str,
) -> list[dict]:
    msgs: list[dict] = [{"role": "system", "content": system_prompt}]
    for role, content in history[-6:]:
        msgs.append({"role": role, "content": f"<player>{content}</player>" if role == "user" else content})
    msgs.append({"role": "user", "content": f"{state_line}\n<player>{player_text}</player>"})
    return msgs
