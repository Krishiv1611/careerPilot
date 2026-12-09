"""Per-user metering of paid providers and the quotas built on it.

Gemini: `llm_daily_quota` successful calls per UTC day.
Search: `search_hourly_quota` searches per rolling hour.
Failed calls are recorded (for cost dashboards) but never count against a user.
"""
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from config import Settings, get_settings
from models.usage_model import UsageEvent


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


def _used(db: Session, user_id: int, provider: str, since: datetime) -> tuple[int, datetime | None]:
    used, oldest = db.query(
        func.coalesce(func.sum(UsageEvent.units), 0), func.min(UsageEvent.created_at)
    ).filter(
        UsageEvent.user_id == user_id,
        UsageEvent.provider == provider,
        UsageEvent.status == "ok",
        UsageEvent.created_at >= since,
    ).one()
    if oldest is not None and oldest.tzinfo is None:
        oldest = oldest.replace(tzinfo=timezone.utc)
    return int(used), oldest


def _status(db, user_id, provider, now, settings):
    start, resets_at = _window(provider, now)
    used, oldest = _used(db, user_id, provider, start)
    if provider == SEARCH and oldest is not None:
        resets_at = oldest + timedelta(hours=1)
    return used, _limit(provider, settings), resets_at


def check_quota(db: Session, *, user_id: int, provider: str, now: datetime | None = None,
                settings: Settings | None = None) -> None:
    used, limit, resets_at = _status(db, user_id, provider, _now(now), settings or get_settings())
    if used >= limit:
        raise QuotaExceeded(provider, limit, resets_at)


def usage_summary(db: Session, user_id: int, now: datetime | None = None,
                  settings: Settings | None = None) -> dict:
    now, settings = _now(now), settings or get_settings()
    summary = {}
    for provider in (GEMINI, SEARCH):
        used, limit, resets_at = _status(db, user_id, provider, now, settings)
        summary[provider] = {"used": used, "limit": limit, "resets_at": resets_at.isoformat()}
    return summary
