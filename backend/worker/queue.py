from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from models.background_job_model import BackgroundJob


def enqueue(
    db: Session,
    kind: str,
    payload: dict,
    *,
    run_at: datetime | None = None,
    dedupe_key: str | None = None,
) -> BackgroundJob:
    job, _ = insert_job(db, kind, payload, run_at or datetime.now(UTC), dedupe_key)
    return job


def insert_job(db: Session, kind: str, payload: dict, run_at: datetime, dedupe_key: str | None):
    values = {"kind": kind, "payload": payload, "run_at": run_at, "dedupe_key": dedupe_key}
    insert = postgres_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    statement = insert(BackgroundJob).values(**values).returning(BackgroundJob)
    if dedupe_key is not None:
        statement = statement.on_conflict_do_nothing(index_elements=["dedupe_key"])
    job = db.scalar(statement)
    if job is not None:
        return job, True
    existing = db.scalars(select(BackgroundJob).where(BackgroundJob.dedupe_key == dedupe_key)).one()
    return existing, False


def claim_next(db: Session, now: datetime) -> BackgroundJob | None:
    statement = (
        select(BackgroundJob)
        .where(BackgroundJob.status == "queued", BackgroundJob.run_at <= now)
        .order_by(BackgroundJob.run_at, BackgroundJob.created_at, BackgroundJob.id)
        .limit(1)
    )
    if db.get_bind().dialect.name == "postgresql":
        statement = statement.with_for_update(skip_locked=True)

    job = db.scalar(statement)
    if job is not None:
        job.status = "running"
        job.locked_at = now
        job.attempts += 1
        db.flush()
    return job
