from uuid import uuid4
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from models.database import get_db
from models.job_model import Job
from models.user_model import User
from services import usage
from services.job_discovery_service import run_job_search
from services.job_reality_service import audit_posting, get_posting_checks
from services.user_job_service import MANUAL_JOB_SOURCE, set_user_job_state
from utils.auth import get_current_user


router = APIRouter(prefix="/discovery", tags=["Job discovery"])


class JobSearchRequest(BaseModel):
    query: str
    location: str | None = None
    employment_type: str | None = None


@router.post("/search")
def search_jobs(
    request: JobSearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        event_id = usage.reserve(db, user_id=current_user.id, provider=usage.SEARCH, feature="discovery")
    except usage.QuotaExceeded as error:
        retry_after = max(1, int((error.resets_at - datetime.now(timezone.utc)).total_seconds()))
        raise HTTPException(
            status_code=429,
            detail=f"Search limit reached ({error.limit} per hour). Try again later.",
            headers={"Retry-After": str(retry_after)},
        ) from error
    try:
        result = run_job_search(request.query, request.location, request.employment_type)
    except Exception:
        usage.settle(db, event_id, status="error")
        raise
    usage.settle(db, event_id, status="ok")
    result["jobs"] = _save_jobs(db, result["jobs"], current_user.id)
    return result


def _save_jobs(db, jobs, user_id):
    saved_jobs = []

    for job in jobs:
        existing_job = db.query(Job).filter(
            Job.url == job["url"],
            Job.source.is_distinct_from(MANUAL_JOB_SOURCE),
        ).first()

        if existing_job:
            if existing_job.job_health is None or any(
                getattr(existing_job, field) != job.get(field) for field in ("title", "company", "description")
            ):
                existing_job.job_health = audit_posting(job)
            existing_job.title = job["title"]
            existing_job.company = job["company"]
            existing_job.location = job.get("location")
            existing_job.employment_type = job.get("employment_type")
            existing_job.experience_level = job.get("experience_level")
            existing_job.description = job.get("description")
            existing_job.source = ", ".join(job.get("sources") or [job.get("source")])
            existing_job.verification_status = job.get("verification_status", "candidate")
            existing_job.posted_date = _parse_date(job.get("posted_date")) or existing_job.posted_date
            existing_job.fetched_at = datetime.now(timezone.utc)
            user_job = set_user_job_state(db, user_id, existing_job.id, "discovered")
            if user_job.state != "dismissed":
                saved_jobs.append(_job_response(existing_job, job, user_job.state))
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
        )
        db.add(record)
        db.flush()
        user_job = set_user_job_state(db, user_id, record.id, "discovered")
        saved_jobs.append(_job_response(record, job, user_job.state))

    db.commit()
    return saved_jobs


def _job_response(record, discovery_data, user_state):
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
    }


def _parse_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None

