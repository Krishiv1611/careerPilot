from datetime import UTC, datetime, time, timedelta
import logging
from time import sleep

from sqlalchemy.orm import Session

from models.database import SessionLocal
from worker.queue import claim_next, insert_job
from worker.registry import tasks


logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 5
JOBS_PER_TICK = 4
POLL_SECONDS = 10
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def _period_start(schedule: str, now: datetime) -> datetime:
    now = now.astimezone(UTC)
    mode, _, specification = schedule.partition(":")
    if mode == "every":
        units = {"m": 60, "h": 3600}
        seconds = int(specification[:-1]) * units[specification[-1]]
        if seconds <= 0:
            raise ValueError("Schedule interval must be positive")
        return datetime.fromtimestamp(now.timestamp() // seconds * seconds, UTC)
    if mode == "daily":
        today = datetime.combine(now.date(), time.fromisoformat(specification), UTC)
        return today if today <= now else today - timedelta(days=1)
    if mode == "weekly":
        weekday, _, clock = specification.partition(":")
        date = now.date() - timedelta(days=(now.weekday() - WEEKDAYS.index(weekday)) % 7)
        this_week = datetime.combine(date, time.fromisoformat(clock), UTC)
        return this_week if this_week <= now else this_week - timedelta(weeks=1)
    raise ValueError(f"Unknown schedule: {schedule}")


def tick_schedules(db: Session, now: datetime) -> int:
    enqueued = 0
    for kind, definition in tasks.items():
        if definition.schedule is None:
            continue
        period = _period_start(definition.schedule, now)
        key = f"{kind}:{period.isoformat()}"
        _, created = insert_job(db, kind, {"period_start": period.isoformat()}, period, key)
        enqueued += created
    return enqueued


def run_once(db: Session, now: datetime) -> int:
    processed = 0
    for _ in range(JOBS_PER_TICK):
        job = claim_next(db, now)
        if job is None:
            db.commit()
            break
        try:
            # Keep the claim lock until completion. A worker crash rolls back
            # the claim and all of the handler's uncommitted database changes.
            with db.begin_nested():
                tasks[job.kind].handler(db, job.payload)
        except Exception as error:
            job.last_error = f"{type(error).__name__}: {error}"[:2000]
            job.status = "failed" if job.attempts >= MAX_ATTEMPTS else "queued"
            if job.status == "queued":
                job.run_at = now + timedelta(minutes=2**job.attempts)
            logger.warning("Background task %s failed on attempt %s", job.kind, job.attempts)
        else:
            job.status = "done"
            job.last_error = None
        job.locked_at = None
        db.commit()
        processed += 1
    return processed


def main():
    import ingest.match_saved  # noqa: F401  register workspace notifications
    import ingest.sync  # noqa: F401  register board tasks
    import services.reminder_service  # noqa: F401  register reminders and digests
    import services.weekly_review_service  # noqa: F401  register weekly reviews

    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            with SessionLocal() as db:
                now = datetime.now(UTC)
                tick_schedules(db, now)
                db.commit()
                processed = run_once(db, now)
        except Exception:
            logger.exception("Background worker poll failed")
            processed = 0
        if processed < JOBS_PER_TICK:
            sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
