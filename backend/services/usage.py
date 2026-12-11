"""Per-user metering of paid providers and the quotas built on it.

Gemini: `llm_daily_quota` successful calls per UTC day.
Search: `search_hourly_quota` searches per rolling hour.
Failed calls are recorded (for cost dashboards) but never count against a user.
"""
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from config import Settings, get_settings
from models.usage_model import UsageEvent
from models.user_model import User


GEMINI = "gemini"
SEARCH = "search"


class QuotaExceeded(Exception):
    def __init__(self, provider: str, limit: int, resets_at: datetime):
        super().__init__(f"{provider} quota of {limit} reached; resets at {resets_at.isoformat()}")
        self.provider = provider
        self.limit = limit
        self.resets_at = resets_at


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(timezone.utc)


def record(db: Session, *, user_id: int, provider: str, feature: str, units: int = 1,
           input_tokens: int = 0, output_tokens: int = 0, status: str = "ok",
           now: datetime | None = None) -> None:
    db.add(UsageEvent(
        user_id=user_id, provider=provider, feature=feature, units=units,
        input_tokens=input_tokens, output_tokens=output_tokens, status=status,
        created_at=_now(now),
    ))
    db.commit()


def _window(provider: str, now: datetime) -> tuple[datetime, datetime]:
    """Return (window_start, resets_at) for a provider."""
    if provider == GEMINI:
        start = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
        return start, start + timedelta(days=1)
    return now - timedelta(hours=1), now + timedelta(hours=1)


def _limit(provider: str, settings: Settings) -> int:
    return settings.llm_daily_quota if provider == GEMINI else settings.search_hourly_quota


def _used(db: Session, user_id: int, provider: str, since: datetime,
          include_pending: bool) -> tuple[int, datetime | None]:
    statuses = ("ok", "pending") if include_pending else ("ok",)
    used, oldest = db.query(
        func.coalesce(func.sum(UsageEvent.units), 0), func.min(UsageEvent.created_at)
    ).filter(
        UsageEvent.user_id == user_id,
        UsageEvent.provider == provider,
        UsageEvent.status.in_(statuses),
        UsageEvent.created_at >= since,
    ).one()
    if oldest is not None and oldest.tzinfo is None:
        oldest = oldest.replace(tzinfo=timezone.utc)
    return int(used), oldest


def _status(db, user_id, provider, now, settings, *, include_pending=False):
    start, resets_at = _window(provider, now)
    used, oldest = _used(db, user_id, provider, start, include_pending)
    if provider == SEARCH and oldest is not None:
        resets_at = oldest + timedelta(hours=1)
    return used, _limit(provider, settings), resets_at


def check_quota(db: Session, *, user_id: int, provider: str, now: datetime | None = None,
                settings: Settings | None = None) -> None:
    used, limit, resets_at = _status(db, user_id, provider, _now(now), settings or get_settings(), include_pending=True)
    if used >= limit:
        raise QuotaExceeded(provider, limit, resets_at)


def reserve(db: Session, *, user_id: int, provider: str, feature: str,
            settings: Settings | None = None) -> int:
    # In PostgreSQL this lock serializes quota admission for a user until the reservation commits.
    db.scalar(select(User.id).where(User.id == user_id).with_for_update())
    now = _now(None)
    check_quota(db, user_id=user_id, provider=provider, now=now, settings=settings)
    event = UsageEvent(user_id=user_id, provider=provider, feature=feature, status="pending", created_at=now)
    db.add(event)
    db.flush()
    event_id = event.id
    db.commit()
    return event_id


def settle(db: Session, event_id: int, *, status: str, input_tokens: int = 0, output_tokens: int = 0) -> None:
    db.execute(update(UsageEvent).where(UsageEvent.id == event_id, UsageEvent.status == "pending").values(
        status=status, input_tokens=input_tokens, output_tokens=output_tokens,
    ))
    db.commit()


def usage_summary(db: Session, user_id: int, now: datetime | None = None,
                  settings: Settings | None = None) -> dict:
    now, settings = _now(now), settings or get_settings()
    summary = {}
    for provider in (GEMINI, SEARCH):
        used, limit, resets_at = _status(db, user_id, provider, now, settings)
        summary[provider] = {"used": used, "limit": limit, "resets_at": resets_at.isoformat()}
    return summary
