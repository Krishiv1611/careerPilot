from datetime import UTC, datetime, timedelta
from hashlib import sha256

from sqlalchemy import case, func, or_, select

from models.company_model import Company
from models.job_model import Job
from models.job_source_model import JobSource


def utc(value):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if not isinstance(value, datetime):
        return None
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def source_observation(posting, previous, description):
    data = {key: posting[key] for key in (
        "posted_timestamp", "updated_timestamp", "compensation", "additional_locations",
    ) if posting.get(key) is not None}
    digest = sha256(description.encode("utf-8")).hexdigest()
    data["description_hash"] = digest
    unchanged = previous.get("description_hash") == digest
    timestamps = ("posted_timestamp", "updated_timestamp")
    advanced = any(
        before and after and after > before
        for before, after in ((utc(previous.get(key)), utc(data.get(key))) for key in timestamps)
    )
    data["redated"] = bool(unchanged and (advanced or previous.get("redated")))
    return data


def _company_rate(db, company_id, now):
    cutoff = now - timedelta(days=14)
    total, closed = db.execute(select(
        func.count(Job.id), func.sum(case((Job.closed_at >= cutoff, 1), else_=0)),
    ).where(Job.company_id == company_id, or_(Job.closed_at.is_(None), Job.closed_at >= cutoff))).one()
    return closed / total if total else None


def compute_signals(db, job, now, *, company=None, source=None, rate=None) -> dict:
    if company is None and job.company_id:
        company = db.get(Company, job.company_id)
    tracked = utc(company.first_synced_at) if company else utc(job.first_seen_at)
    mature = bool(tracked and now - tracked >= timedelta(days=14))
    if mature and rate is None:
        rate = _company_rate(db, job.company_id, now)
    cutoff = now - timedelta(days=90)
    reposts = sum(1 for value in job.reopened_at or [] if (moment := utc(value)) and moment >= cutoff)
    if source is None and job.company_id:
        source = db.scalar(select(JobSource).where(
            JobSource.company_id == job.company_id, JobSource.provider_job_id == job.provider_job_id,
        ))
    redated = bool(source and (source.provider_data or {}).get("redated"))
    dates = [date for date in (utc(job.posted_at), utc(job.first_seen_at)) if date]
    end = utc(job.closed_at) or now
    return {
        "days_open": max(0, (end - min(dates)).days) if dates else None,
        "repost_count_90d": reposts,
        "redated": redated,
        "company_close_rate_14d": rate if mature else None,
        "tracking_since": tracked.date().isoformat() if tracked else None,
        "mature": mature,
    }


def refresh_signals(db, company, now):
    first = utc(company.first_synced_at)
    rate = _company_rate(db, company.id, now) if first and now - first >= timedelta(days=14) else None
    rows = db.execute(select(Job, JobSource).outerjoin(
        JobSource, (JobSource.company_id == Job.company_id) & (JobSource.provider_job_id == Job.provider_job_id),
    ).where(Job.company_id == company.id))
    for job, source in rows:
        job.signals = compute_signals(db, job, now, company=company, source=source, rate=rate)
