"""The daily break: players cannot use the game between BREAK_START and BREAK_END, Algiers time (UTC+1, no daylight saving)."""

from datetime import UTC, datetime, timedelta, timezone

from app.config import Settings

ALGIERS = timezone(timedelta(hours=1))


def _minutes(clock: str) -> int:
    hours, minutes = clock.split(":")
    return int(hours) * 60 + int(minutes)


def now_algiers() -> datetime:
    return datetime.now(UTC).astimezone(ALGIERS)


def on_break(settings: Settings, now: datetime | None = None) -> bool:
    if not settings.break_enabled:
        return False
    moment = (now or now_algiers()).astimezone(ALGIERS)
    current = moment.hour * 60 + moment.minute
    return _minutes(settings.break_start) <= current < _minutes(settings.break_end)
