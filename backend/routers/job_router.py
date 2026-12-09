from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator
from sqlalchemy.orm import Session

from models.database import get_db
from models.application_model import Application
from models.job_model import Job
from models.match_model import MatchResult
from models.resume_model import Resume
from models.user_job_model import UserJob
from models.schemas import JobResponseModel
from models.user_model import User
from services.matching_service import match_resume_to_job
from services.user_job_service import MANUAL_JOB_SOURCE, find_user_job, set_user_job_state, should_show_user_job
from utils.auth import get_current_user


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
    job = Job(
        id=str(uuid4()),
        title=request.title,
        company=request.company,
        location=request.location or None,
        description=request.description,
        url=str(request.url) if request.url else None,
        source=MANUAL_JOB_SOURCE,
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
        analysis = match_resume_to_job(resume.raw_text, job.description, job_title=job.title)
        match = MatchResult(
            id=str(uuid4()),
            user_id=current_user.id,
            resume_id=resume.id,
            job_id=job.id,
            eligible=analysis["eligibility_status"] == "eligible",
            **analysis,
        )
        db.add(match)

    db.commit()
    return _job_response(job, user_job.state)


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
        if not job or job.source == MANUAL_JOB_SOURCE:
            raise HTTPException(status_code=404, detail="Job not found in your workspace.")
        user_job = set_user_job_state(db, user_id, job.id, "discovered")
        return job, user_job
    return row


def _job_response(job, user_state):
    from services.job_reality_service import audit_job_reality

    health = audit_job_reality(
        job.title or "",
        job.description or "",
        company=job.company or "",
    )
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
        "job_health": health,
    }
