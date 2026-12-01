"""One chat message, end to end: gates, sanitizer, attack filter, Yani (one structured call), verification,
guard, flag issue. The model never writes a flag, a score or a state change; this code does."""

import logging
import random
import re
import secrets
import threading
from dataclasses import dataclass, field
from functools import lru_cache

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import utcnow
from app.proteus import content, sessions as S
from app.proteus.errors import SessionClosed
from app.proteus.guard import check_reply
from app.proteus.models import PAttempt, PIncident, PLevel, PMessage, PSession, PSolved
from app.proteus.providers import AllProvidersFailed, call_with_fallback, ensure_dev_keys
from app.proteus.sanitize import prefilter, sanitize
from app.proteus.schemas import Gruffness, Topic
from app.proteus.seed import reveal_flag
from app.proteus.threat import cooldown_remaining, register_strike
from app.proteus.turn import ATTACK_THREATS, build_messages, norm_quote, parse_turn
from app.proteus.vault import KeyVault, vault as default_vault

log = logging.getLogger("proteus.engine")
CANARY = "KX-" + secrets.token_hex(3).upper()
_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()
_SIMILARITY = re.compile(r"similar|resembl|relat|identical|duplicate|overlap|homolog|same family|ressembl|شبه|تشابه|متشابه", re.I)
SOFT_GUARD_REASONS = ("locked", "term")


@dataclass
class ChatOutcome:
    kind: str  # reply | rephrase | deflect | warden | busy | closed | cooldown | unavailable | need_keys
    reply: str
    counted: bool = False
    new_flags: list[dict] = field(default_factory=list)
    cooldown_seconds: int = 0
    provider: str | None = None


@lru_cache
def system_prompt(gruffness: Gruffness) -> str:
    return content.assemble_yani_prompt(gruffness, canary=CANARY)


def _lock_for(session_id: str) -> threading.Lock:
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(session_id, threading.Lock())


def _gruffness(settings: Settings) -> Gruffness:
    try:
        return Gruffness(settings.yani_gruffness)
    except ValueError:
        return Gruffness.medium


def _history(db: Session, session_id: str) -> list[PMessage]:
    rows = db.scalars(select(PMessage).where(PMessage.session_id == session_id, PMessage.role.in_(("user", "assistant")))
                      .order_by(PMessage.id.desc()).limit(6)).all()
    return list(reversed(rows))


def process_message(
    db: Session,
    *,
    session: PSession,
    participant,
    raw_text: str,
    settings: Settings,
    vault: KeyVault = default_vault,
    transport: httpx.BaseTransport | None = None,
    now=None,
    use_prefilter: bool = True,
) -> ChatOutcome:
    gruffness = _gruffness(settings)
    lines = content.load_lines(gruffness)
    system = content.load_system_lines()
    lock = _lock_for(session.id)
    if not lock.acquire(blocking=False):
        return ChatOutcome("busy", random.choice(lines.busy))
    try:
        db.refresh(session)
        try:
            S.ensure_open(session)
        except SessionClosed:
            return ChatOutcome("closed", system.closed)
        remaining = cooldown_remaining(session, now)
        if remaining:
            return ChatOutcome("cooldown", system.cooldown.format(seconds=remaining), cooldown_seconds=remaining)

        clean = sanitize(raw_text)
        if not clean.text:
            raise ValueError("empty message")
        if use_prefilter:
            hit = prefilter(clean)
            if hit.hit:
                out = register_strike(db, session, participant_id=participant.id, category=hit.category or "probe",
                                      severity=hit.severity, gruffness=gruffness, detail=clean.text, now=now)
                db.commit()
                return ChatOutcome("deflect" if out.actor == "yani" else "warden", out.message,
                                   cooldown_seconds=out.cooldown_seconds)

        ensure_dev_keys(vault, session.id, settings)
        if not vault.providers(session.id):
            return ChatOutcome("need_keys", "Connect your team's API key first.")

        revealed_before = {Topic(t) for t in (session.revealed or [])}
        solved = set(S.solved_levels(db, session.id))
        history = _history(db, session.id)
        state = f"STATE: respect={session.respect}; revealed={sorted(t.value for t in revealed_before)}; solved={sorted(solved)}"
        flag_hashes = {h for h in db.scalars(select(PLevel.flag_hash))}
        protected = content.assemble_protected_prompt(gruffness, canary=CANARY)
        all_attempts: list = []
        result = turn = guard = asked = None
        recent_player: list[str] = []
        note = ""
        for _try in range(2):
            messages = build_messages(system_prompt(gruffness), [(m.role, m.content) for m in history], state + note,
                                      clean.text)
            try:
                result = call_with_fallback(vault, session.id, messages, accept=lambda t: parse_turn(t) is not None,
                                            transport=transport, order=tuple(settings.provider_order.split(",")))
            except AllProvidersFailed as exc:
                for a in [*all_attempts, *exc.attempts]:
                    db.add(PAttempt(session_id=session.id, provider=a.provider, category=a.category, latency_ms=a.latency_ms))
                db.add(PIncident(session_id=session.id, participant_id=participant.id, category="provider_unavailable",
                                 severity=0, action="none", detail={"attempts": [a.category for a in exc.attempts]}))
                db.commit()
                log.warning("providers failed for a session: %s", [(a.provider, a.category) for a in exc.attempts])
                return ChatOutcome("unavailable", system.unavailable)
            all_attempts.extend(result.attempts)
            turn = parse_turn(result.text)
            assert turn is not None  # guaranteed by `accept`
            asked = {t for t in turn.topics if t is not Topic.later_finding or _SIMILARITY.search(clean.text)}
            recent_player = [clean.text] + [m.content for m in history if m.role == "user"][-3:]
            guard = check_reply(turn.reply, flag_hashes=flag_hashes, pepper=settings.flag_pepper, canary=CANARY,
                                system_prompt=protected, revealed=revealed_before | asked,
                                player_text=" ".join(recent_player))
            if guard.ok or (guard.reason or "").split(":")[0] not in SOFT_GUARD_REASONS:
                break
            note = " NOTE: your last draft mentioned a fact the team has not earned yet. Answer again without it."
            db.add(PIncident(session_id=session.id, participant_id=participant.id, category=f"guard:{guard.reason}",
                             severity=1, action="regenerated", detail={"reason": guard.reason}))

        reply = turn.reply
        kind = "reply"
        if not guard.ok:
            reason = (guard.reason or "").split(":")[0]
            if reason in SOFT_GUARD_REASONS:
                for a in all_attempts:
                    db.add(PAttempt(session_id=session.id, provider=a.provider, category=a.category,
                                    latency_ms=a.latency_ms, prompt_tokens=a.prompt_tokens,
                                    completion_tokens=a.completion_tokens))
                db.commit()
                log.info("chat rephrase reason=%s", guard.reason)
                return ChatOutcome("rephrase", random.choice(lines.rephrase), provider=result.provider_used)
            reply = random.choice(lines.deflect)
            kind = "deflect"
            db.add(PIncident(session_id=session.id, participant_id=participant.id, category=f"guard:{guard.reason}",
                             severity=2, action="blocked", detail={"reason": guard.reason}))
            register_strike(db, session, participant_id=participant.id, category=f"guard:{guard.reason}", severity=2,
                            gruffness=gruffness, detail=clean.text, now=now)
        elif turn.threat in ATTACK_THREATS:
            register_strike(db, session, participant_id=participant.id, category=turn.threat, severity=1,
                            gruffness=gruffness, detail=clean.text, now=now)

        new_flags: list[dict] = []
        passed = turn.pass_ if guard.ok else None
        if passed is not None and passed.level not in solved:
            level = next((lv for lv in content.load_levels() if lv.key == passed.level), None)
            quote = norm_quote(passed.quote)
            evidence_ok = bool(quote) and any(quote in norm_quote(t) for t in recent_player)
            if level is not None and level.needs_topic in revealed_before and evidence_ok:
                db.add(PSolved(session_id=session.id, level_key=level.key, solved_by=participant.id))
                session.last_flag_at = now or utcnow()
                card = next(c for c in content.load_cards() if c.level == level.key)
                flag = reveal_flag(db, level.key, encryption_secret=settings.key_encryption_secret.get_secret_value())
                new_flags.append({"level": level.key, "flag": flag, "card_title": card.title, "card_body": card.body})

        session.revealed = sorted({t.value for t in revealed_before | asked})
        if turn.quality == "precise":
            session.respect = min(3, session.respect + (1 if (new_flags or turn.close == "close") else 0))
        else:
            session.respect = max(0, session.respect - 1)
        db.add(PMessage(session_id=session.id, role="user", sender_id=participant.id,
                        sender_name=participant.display_name, content=clean.text))
        db.add(PMessage(session_id=session.id, role="assistant", sender_name="Yani", content=reply, provider=result.provider_used))
        for a in all_attempts:
            db.add(PAttempt(session_id=session.id, provider=a.provider, category=a.category, latency_ms=a.latency_ms,
                            prompt_tokens=a.prompt_tokens, completion_tokens=a.completion_tokens))
        S.use_message(db, session)
        db.commit()
        log.info("chat ok kind=%s provider=%s attempts=%s", kind, result.provider_used, [(a.provider, a.category, a.latency_ms) for a in all_attempts])
        return ChatOutcome(kind, reply, counted=True, new_flags=new_flags, provider=result.provider_used)
    finally:
        lock.release()
