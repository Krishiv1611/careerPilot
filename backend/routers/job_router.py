from datetime import datetime, timezone
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator
from sqlalchemy.orm import Session

from ingest.sync import lock_index, merge_posting
from models.company_model import Company
from models.database import get_db
from models.application_model import Application
from models.job_model import Job
from models.resume_model import Resume
from models.user_job_model import UserJob
from models.schemas import JobResponseModel
from models.user_model import User
from services.job_reality_service import audit_posting, get_posting_checks
from services.fit_report_service import compute_fit_report
from services.capture_service import resolve_url
from services.user_job_service import CAPTURE_TEXT_SOURCE, MANUAL_JOB_SOURCE, PRIVATE_JOB_SOURCES, find_user_job, set_user_job_state, should_show_user_job
from utils.auth import get_current_user
from worker.queue import enqueue


router = APIRouter(prefix="/jobs", tags=["Jobs"])


class CustomJobRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    company: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=50000)
    location: str | None = Field(default=None, max_length=200)
    url: HttpUrl | None = None

    @field_validator("url", mode="before")
    @classmethod
    def strip_posting_url(cls, value):
        return (value.strip() or None) if isinstance(value, str) else value

    @field_validator("url")
    @classmethod
    def validate_posting_url(cls, value):
        if value and (value.host == "custom-job.local" or value.username or value.password):
            raise ValueError("Enter a posting URL without credentials.")
        return value


@router.post("/custom", response_model=JobResponseModel)
def add_custom_job(
    request: CustomJobRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _create_user_posting(request, db, current_user)


def _create_user_posting(request, db, current_user, source=MANUAL_JOB_SOURCE):
    job = Job(
        id=str(uuid4()),
        title=request.title,
        company=request.company,
        location=request.location or None,
        description=request.description,
        job_health=audit_posting(request.model_dump(include={"title", "company", "description"})),
        url=str(request.url) if request.url else None,
        source=source,
        verification_status="user_entered",
        fetched_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.flush()
    user_job = set_user_job_state(db, current_user.id, job.id, "saved")

    resume = (
        db.query(Resume)
        .filter(Resume.user_id == current_user.id)
        .order_by(Resume.created_at.desc())
        .first()
    )
    if resume and resume.raw_text:
        compute_fit_report(db, user=current_user, job=job, resume=resume)

    db.commit()
    return _job_response(job, user_job.state)


class CaptureRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    url: str = Field(min_length=1, max_length=4000)
    page_text: str | None = Field(default=None, max_length=50_000)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    company: str | None = Field(default=None, min_length=1, max_length=200)


@router.post("/capture", response_model=JobResponseModel)
def capture_job(request: CaptureRequest, db=Depends(get_db), user=Depends(get_current_user)):
    with httpx.Client(trust_env=False, limits=httpx.Limits(max_keepalive_connections=0)) as client:
        result = resolve_url(request.url, client)
    if "reason" in result:
        if result["reason"] != "blocked" and request.page_text and request.title and request.company:
            pending = CustomJobRequest(url=request.url, title=request.title, company=request.company,
                                       description=request.page_text)
            return _create_user_posting(pending, db, user, source=CAPTURE_TEXT_SOURCE)
        raise HTTPException(status_code=422, detail={"code": "capture_miss", "reason": result["reason"]})

    lock_index(db)
    provider, slug = result.get("provider"), result.get("board_slug")
    board = None
    if provider and slug:
        board = db.query(Company).filter(Company.provider == provider, Company.board_slug == slug).first()
        if board is None:
            board = Company(name=result["company"], provider=provider, board_slug=slug, active=False)
            db.add(board)
            db.flush()
            enqueue(db, "companies.verify", {"company_id": board.id}, dedupe_key=f"verify-company:{board.id}")
    existing = db.query(Job).filter(
        Job.url == result["url"],
        *(Job.source.is_distinct_from(source) for source in PRIVATE_JOB_SOURCES),
    ).first()
    job, _, _ = merge_posting(db, result, company=board.name if board else result["company"], source="capture",
                              now=datetime.now(timezone.utc), existing_job=existing)
    if provider and not job.provider:
        job.verification_status = "verified_ats"
    saved = set_user_job_state(db, user.id, job.id, "saved")
    db.commit()
    return _job_response(job, saved.state)


@router.get("/all", response_model=list[JobResponseModel])
def get_all_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(Job, UserJob).join(
        UserJob,
        UserJob.job_id == Job.id,
    ).filter(
        UserJob.user_id == current_user.id,
    ).order_by(Job.fetched_at.desc().nullslast()).all()
    return [
        _job_response(job, user_job.state)
        for job, user_job in rows
        if should_show_user_job(user_job.state, job.fetched_at)
    ]


@router.get("/saved", response_model=list[JobResponseModel])
def get_saved_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = db.query(Job, UserJob).join(
        UserJob,
        UserJob.job_id == Job.id,
    ).filter(
        UserJob.user_id == current_user.id,
        UserJob.state == "saved",
    ).order_by(
        UserJob.updated_at.desc().nullslast(),
        Job.fetched_at.desc().nullslast(),
    ).all()
    return [
        _job_response(job, user_job.state)
        for job, user_job in rows
    ]


@router.post("/{job_id}/save", response_model=JobResponseModel)
def save_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job, _ = _get_user_job(db, job_id, current_user.id)
    user_job = set_user_job_state(db, current_user.id, job.id, "saved")
    db.commit()
    return _job_response(job, user_job.state)


@router.post("/{job_id}/unsave", response_model=JobResponseModel)
def unsave_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job, user_job = _get_user_job(db, job_id, current_user.id)
    user_job.state = "discovered"
    user_job.updated_at = datetime.now(timezone.utc)
    db.commit()
    return _job_response(job, user_job.state)


@router.post("/{job_id}/dismiss", response_model=JobResponseModel)
def dismiss_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job, _ = _get_user_job(db, job_id, current_user.id)
    tracked_application = db.query(Application).filter(
        Application.user_id == current_user.id,
        Application.job_id == job.id,
    ).first()
    if tracked_application:
        raise HTTPException(
            status_code=409,
            detail="Remove the tracked application before dismissing this job.",
        )
    user_job = set_user_job_state(db, current_user.id, job.id, "dismissed")
    db.commit()
    return _job_response(job, user_job.state)


@router.get("/{job_id}", response_model=JobResponseModel)
def get_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job, user_job = _get_user_job(db, job_id, current_user.id)
    return _job_response(job, user_job.state)


def _get_user_job(db, job_id, user_id):
    row = find_user_job(db, user_id, job_id, include_dismissed=True)
    if not row:
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job or job.source in PRIVATE_JOB_SOURCES:
            raise HTTPException(status_code=404, detail="Job not found in your workspace.")
        user_job = set_user_job_state(db, user_id, job.id, "discovered")
        return job, user_job
    return row


def _job_response(job, user_state):
    legacy_manual_entry = job.source == MANUAL_JOB_SOURCE and job.verification_status == "verified_user"
    url = job.url
    if legacy_manual_entry and (url or "").startswith("https://custom-job.local/"):
        url = None
    return {
        "id": job.id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "employment_type": None if legacy_manual_entry else job.employment_type,
        "experience_level": None if legacy_manual_entry else job.experience_level,
        "skills": job.skills or [],
        "description": job.description,
        "salary_range": job.salary_range,
        "url": url,
        "posted_date": job.posted_date,
        "source": job.source,
        "verification_status": "user_entered" if legacy_manual_entry else job.verification_status,
        "fetched_at": job.fetched_at,
        "user_state": user_state,
        "job_health": get_posting_checks(job),
        "facts": job.facts,
        "signals": job.signals,
        "posted_at": job.posted_at,
        "first_seen_at": job.first_seen_at,
        "last_seen_at": job.last_seen_at,
        "closed_at": job.closed_at,
    }
