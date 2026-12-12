from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from config import get_settings
from ingest.adapters import adapters
from ingest.adapters.normalize import stable_job_id
from ingest.extract import extract_facts
from ingest.fingerprint import fingerprint
from ingest.signals import refresh_signals, source_observation, utc
from models.company_model import Company
from models.job_model import Job
from models.job_source_model import JobSource
from worker.queue import enqueue
from worker.registry import task


def _timestamp(value) -> datetime | None:
    if not value:
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000, UTC)
        moment = datetime.fromisoformat(str(value))
        return moment.astimezone(UTC) if moment.tzinfo else moment.replace(tzinfo=UTC)
    except (ValueError, OverflowError, OSError):
        return None


def lock_index(db: Session) -> None:
    """Serialize index writes so simultaneous snapshots cannot create duplicate jobs."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(select(func.pg_advisory_xact_lock(286547123)))


def _find_job(db, posting, name, board, identity):
    posting_id = posting.get("provider_job_id")
    if board and posting_id:
        exact = db.scalar(select(Job).where(Job.provider == board.provider, Job.provider_job_id == posting_id))
        if exact is not None:
            return exact
        previous = db.get(Job, stable_job_id(board.provider, name, posting_id))
        if previous is not None:
            return previous
    return db.scalar(select(Job).where(Job.fingerprint == identity)
                     .order_by(Job.closed_at.is_not(None), Job.first_seen_at, Job.id).limit(1))


def merge_posting(db: Session, posting: dict, *, company: str, source: str, now: datetime,
                  board: Company | None = None, existing_job: Job | None = None):
    """Upsert one canonical job and its source inside the caller's index transaction."""
    title = posting["title"].strip()
    location = posting.get("location")
    url = posting["url"]
    posting_id = posting.get("provider_job_id")
    identity = fingerprint(company, title, location)
    existing_source = None
    if board:
        existing_source = db.scalar(select(JobSource).where(
            JobSource.company_id == board.id, JobSource.provider_job_id == posting_id,
        ))
    job = existing_job
    if job is None:
        job = db.get(Job, existing_source.job_id) if existing_source else _find_job(db, posting, company, board, identity)
    created = job is None
    description = posting.get("description") or ""
    posted = _timestamp(posting.get("posted_timestamp") or posting.get("posted_at"))
    if created:
        identifier = stable_job_id(board.provider, company, posting_id) if board else str(uuid4())
        job = Job(id=identifier, title=title, company=company, location=location, fingerprint=identity)
        db.add(job)
    primary_source = board and (job.company_id is None or (
        job.company_id == board.id and job.provider_job_id == posting_id
    ))
    changed = False
    if (board or not job.provider) and description and description != job.description and (
        existing_source and primary_source or len(description) > len(job.description or "")
    ):
        job.description = description
        changed = True
    if created or primary_source:
        changed |= (job.title, job.location, job.url, job.employment_type, job.is_remote) != (
            title, location, url, posting.get("employment_type"), posting.get("is_remote"),
        )
        job.title = title
        job.company = company
        job.location = location
        job.url = url
        job.fingerprint = identity
        job.employment_type = posting.get("employment_type")
        job.is_remote = posting.get("is_remote")
        if posted:
            job.posted_at = posted
            job.posted_date = posted.date()
        if board:
            job.company_id = board.id
            job.provider = board.provider
            job.provider_job_id = posting_id
            job.source = f"{source.capitalize()} Public ATS Feed"
            job.verification_status = "verified_ats"
        elif created:
            job.source = source
    if board or not job.provider:
        job.first_seen_at = job.first_seen_at or now
        job.last_seen_at = now
        job.fetched_at = now
    if board:
        cutoff = now - timedelta(days=90)
        prior_close = utc(job.closed_at)
        if prior_close and prior_close >= cutoff:
            job.reopened_at = [value for value in job.reopened_at or [] if utc(value) and utc(value) >= cutoff] + [now.isoformat()]
        job.closed_at = None
    db.flush()
    record = existing_source or db.scalar(select(JobSource).where(
        JobSource.job_id == job.id, JobSource.source == source, JobSource.url == url,
    ))
    if record is None:
        record = JobSource(job_id=job.id, source=source, url=url)
        db.add(record)
    record.seen_at = now
    compensation = posting.get("compensation")
    compensation_changed = compensation != (record.provider_data or {}).get("compensation")
    if board:
        record.company_id = board.id
        record.provider_job_id = posting_id
        record.url = url
        record.closed_at = None
        record.provider_data = source_observation(posting, record.provider_data or {}, description)
    if created or changed or job.facts is None or compensation_changed:
        if compensation is None and job.company_id and not primary_source:
            primary = db.scalar(select(JobSource).where(
                JobSource.company_id == job.company_id, JobSource.provider_job_id == job.provider_job_id,
            ))
            compensation = (primary.provider_data or {}).get("compensation") if primary else None
        job.facts = extract_facts(job.title, job.description or "", compensation)
    db.flush()
    return job, created, changed


def _close_stale_sources(db: Session, company: Company, previous: datetime, now: datetime) -> int:
    stale = db.scalars(select(JobSource).where(
        JobSource.company_id == company.id, JobSource.closed_at.is_(None), JobSource.seen_at < previous,
    )).all()
    for record in stale:
        record.closed_at = now
    db.flush()
    closed = 0
    for identifier in {record.job_id for record in stale}:
        other = db.scalar(select(JobSource).where(
            JobSource.job_id == identifier, JobSource.company_id.is_not(None), JobSource.closed_at.is_(None),
        ).order_by(JobSource.seen_at.desc(), JobSource.id).limit(1))
        job = db.get(Job, identifier)
        if other is None and job and job.closed_at is None:
            job.closed_at = now
            closed += 1
        elif other and job and any(record.job_id == identifier and record.url == job.url for record in stale):
            job.url = other.url
            job.source = f"{other.source.capitalize()} Public ATS Feed"
    return closed


def _valid_posting(posting: dict) -> bool:
    if not all(isinstance(posting.get(key), str) and posting[key].strip() for key in ("title", "url", "provider_job_id")):
        return False
    try:
        target = urlsplit(posting["url"])
        return target.scheme in {"http", "https"} and bool(target.hostname) and not target.username
    except ValueError:
        return False


def sync_company(db: Session, company: Company, client: httpx.Client, now: datetime) -> dict:
    stats = {"seen": 0, "new": 0, "updated": 0, "closed": 0}
    if company.provider in get_settings().disabled_providers:
        return stats
    fetch = adapters[company.provider]
    try:
        result = fetch(company.board_slug, client)
    except (ValueError, TypeError, AttributeError):
        result = {"status": "error", "postings": []}
    lock_index(db)
    db.refresh(company)
    previous = company.last_synced_at
    if previous and previous.replace(tzinfo=UTC) >= now:
        return stats
    company.last_status = result["status"]
    if result["status"] != "ok" or any(not _valid_posting(posting) for posting in result["postings"]):
        if company.last_status == "ok":
            company.last_status = "error"
        company.consecutive_failures += 1
        return stats

    for posting in result["postings"]:
        _, created, changed = merge_posting(db, posting, company=company.name, source=company.provider, now=now, board=company)
        stats["seen"] += 1
        stats["new"] += created
        stats["updated"] += changed and not created
    if previous:
        stats["closed"] = _close_stale_sources(db, company, previous, now)
    company.first_synced_at = company.first_synced_at or now
    company.last_synced_at = now
    company.consecutive_failures = 0
    db.flush()
    refresh_signals(db, company, now)
    return stats


@task("ingest.sync_all", schedule="every:6h")
def sync_all(db: Session, payload: dict) -> None:
    window = payload["period_start"]
    for company_id in db.scalars(select(Company.id).where(Company.active.is_(True))):
        enqueue(db, "ingest.sync_company", {"company_id": company_id}, dedupe_key=f"sync:{company_id}:{window}")


@task("ingest.sync_company")
def sync_company_job(db: Session, payload: dict) -> None:
    company = db.get(Company, payload["company_id"])
    if company and company.active:
        with httpx.Client() as client:
            sync_company(db, company, client, datetime.now(UTC))


@task("companies.verify")
def verify_company_job(db: Session, payload: dict) -> None:
    company = db.get(Company, payload["company_id"])
    if company is None or company.active:
        return
    result = None
    if company.provider not in get_settings().disabled_providers:
        with httpx.Client() as client:
            result = adapters[company.provider](company.board_slug, client)
    if result:
        company.last_status = result["status"]
        company.active = result["status"] == "ok"
        if company.active:
            enqueue(db, "ingest.sync_company", {"company_id": company.id}, dedupe_key=f"sync-verified:{company.id}")
