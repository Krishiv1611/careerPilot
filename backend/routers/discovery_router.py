from uuid import uuid4
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from config import get_settings
from ingest.extract import extract_facts
from ingest.fingerprint import fingerprint
from ingest.sync import lock_index, merge_posting
from models.database import get_db
from models.job_model import Job
from models.user_model import User
from services import usage
from services.index_search import candidate_profile, eligibility, index_results, search_index
from services.job_discovery_service import build_search_query, run_job_search, search_serpapi, search_tavily
from services.job_reality_service import audit_posting, get_posting_checks
from services.user_job_service import PRIVATE_JOB_SOURCES, set_user_job_state
from utils.auth import get_current_user


router = APIRouter(prefix="/discovery", tags=["Job discovery"])


class JobSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    employment_type: str | None = Field(default=None, max_length=80)
    posted_within_days: int | None = Field(default=None, ge=1, le=365)
    widen: bool = False


@router.post("/search")
def search_jobs(
    request: JobSearchRequest,
    widen: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = candidate_profile(db, current_user.id)
    query = {"role": request.query, "location": request.location, "employment_type": request.employment_type}
    indexed = search_index(db, query, posted_within_days=request.posted_within_days)
    external = []
    warnings = []
    if widen or request.widen:
        result = _widen_search(db, current_user.id, request)
        external = _save_jobs(db, result["jobs"], current_user.id, profile)
        warnings = result.get("warnings", [])
    jobs = index_results(db, current_user.id, indexed, profile)
    known = {job["id"] for job in jobs}
    jobs.extend(job for job in external if job["id"] not in known)
    db.commit()
    return {"query": build_search_query(request.query, request.location, request.employment_type),
            "jobs": jobs, "warnings": warnings}


def _widen_search(db, user_id, request):
    try:
        event_id = usage.reserve(db, user_id=user_id, provider=usage.SEARCH, feature="discovery")
    except usage.QuotaExceeded as error:
        retry_after = max(1, int((error.resets_at - datetime.now(timezone.utc)).total_seconds()))
        raise HTTPException(
            status_code=429,
            detail=f"Search limit reached ({error.limit} per hour). Try again later.",
            headers={"Retry-After": str(retry_after)},
        ) from error
    try:
        disabled = get_settings().disabled_providers
        providers = [provider for name, provider in (("serpapi", search_serpapi), ("tavily", search_tavily)) if name not in disabled]
        result = run_job_search(request.query, request.location, request.employment_type, providers=providers) if providers else {"jobs": [], "warnings": []}
    except Exception:
        usage.settle(db, event_id, status="error")
        raise
    usage.settle(db, event_id, status="ok")
    return result


def _save_jobs(db, jobs, user_id, profile=None):
    saved_jobs = {}
    if jobs:
        lock_index(db)

    for job in jobs:
        key = fingerprint(job["company"], job["title"], job.get("location"))
        existing_job = db.query(Job).filter(
            Job.url == job["url"],
            *(Job.source.is_distinct_from(source) for source in PRIVATE_JOB_SOURCES),
        ).first() or db.query(Job).filter(Job.fingerprint == key).first()

        if existing_job:
            if existing_job.closed_at:
                continue
            if not existing_job.provider:
                if existing_job.job_health is None or any(
                    getattr(existing_job, field) != job.get(field) for field in ("title", "company", "description")
                ):
                    existing_job.job_health = audit_posting(job)
                for field in ("title", "company", "location", "employment_type", "experience_level", "description"):
                    setattr(existing_job, field, job.get(field))
                existing_job.facts = extract_facts(existing_job.title, existing_job.description or "")
                existing_job.source = ", ".join(job.get("sources") or [job.get("source")])
                existing_job.verification_status = job.get("verification_status", "candidate")
                existing_job.posted_date = _parse_date(job.get("posted_date")) or existing_job.posted_date
                existing_job.fetched_at = datetime.now(timezone.utc)
            for source in job.get("sources") or [job.get("source")]:
                if source:
                    # Attach provider evidence to the existing record, without changing the employer listing.
                    source_name = str(source).casefold().split()[0][:32]
                    if existing_job.fingerprint is None:
                        existing_job.fingerprint = key
                    merge_posting(db, job, company=job["company"], source=source_name,
                                  now=datetime.now(timezone.utc), existing_job=existing_job)
            user_job = set_user_job_state(db, user_id, existing_job.id, "discovered")
            db.flush()
            if user_job.state != "dismissed":
                saved_jobs[existing_job.id] = _job_response(existing_job, job, user_job.state, profile)
            continue

        record = Job(
            id=str(uuid4()),
            title=job["title"],
            company=job["company"],
            location=job.get("location"),
            employment_type=job.get("employment_type"),
            experience_level=job.get("experience_level"),
            skills=job.get("skills") or [],
            description=job.get("description"),
            job_health=audit_posting(job),
            salary_range=job.get("salary_range"),
            url=job["url"],
            source=", ".join(job.get("sources") or [job.get("source")]),
            verification_status=job.get("verification_status", "candidate"),
            posted_date=_parse_date(job.get("posted_date")),
            fetched_at=datetime.now(timezone.utc),
            fingerprint=key,
            facts=extract_facts(job["title"], job.get("description") or ""),
        )
        db.add(record)
        db.flush()
        user_job = set_user_job_state(db, user_id, record.id, "discovered")
        db.flush()
        for source in job.get("sources") or [job.get("source")]:
            if source:
                merge_posting(db, job, company=job["company"], source=str(source).casefold().split()[0][:32],
                              now=datetime.now(timezone.utc), existing_job=record)
        saved_jobs[record.id] = _job_response(record, job, user_job.state, profile)

    db.commit()
    return list(saved_jobs.values())


def _job_response(record, discovery_data, user_state, profile=None):
    return {
        "id": record.id,
        "title": record.title,
        "company": record.company,
        "location": record.location,
        "employment_type": record.employment_type,
        "experience_level": record.experience_level,
        "skills": record.skills or [],
        "description": record.description,
        "salary_range": record.salary_range,
        "url": record.url,
        "source": record.source,
        "sources": discovery_data.get("sources") or [record.source],
        "verification_status": record.verification_status,
        "posted_date": record.posted_date.isoformat() if record.posted_date else None,
        "fetched_at": record.fetched_at,
        "user_state": user_state,
        "job_health": get_posting_checks(record),
        "facts": record.facts,
        "eligibility": eligibility(record.facts, profile),
    }


def _parse_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None

