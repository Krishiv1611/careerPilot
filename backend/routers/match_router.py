from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from models.database import get_db
from models.resume_model import Resume
from models.resume_version_model import ResumeVersion
from models.user_model import User
from services.fit_report_service import compute_fit_report, find_fit_report, fit_preview_for_version, fit_report_response
from services.user_job_service import find_user_job
from utils.auth import get_current_user


router = APIRouter(prefix="/matches", tags=["Job matching"])


class FitReportRequest(BaseModel):
    job_id: str = Field(max_length=64)
    resume_id: str | None = Field(default=None, max_length=64)
    resume_version_id: str | None = Field(default=None, max_length=64)


@router.post("/fit-report")
def post_fit_report(
    request: FitReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = _get_job(db, current_user.id, request.job_id)
    resume, version = _get_resume_reference(db, current_user.id, request.resume_id, request.resume_version_id)
    if resume is None and version is None:
        raise HTTPException(status_code=400, detail="Add a resume before checking your fit.")
    report = compute_fit_report(db, user=current_user, job=job, resume=resume, resume_version=version)
    response = fit_report_response(report)
    db.commit()
    return response


@router.get("/fit-report")
def get_fit_report(
    job_id: str | None = Query(default=None, max_length=64),
    resume_id: str | None = Query(default=None, max_length=64),
    resume_version_id: str | None = Query(default=None, max_length=64),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if job_id is None:
        if resume_version_id is None:
            raise HTTPException(status_code=422, detail="Choose a job or a resume version with a pasted description.")
        _, version = _get_resume_reference(db, current_user.id, resume_id, resume_version_id)
        if version.job_id is not None:
            raise HTTPException(status_code=422, detail="Include the job ID for a version linked to a job.")
        return fit_preview_for_version(version)

    _get_job(db, current_user.id, job_id)
    resume, version = _get_resume_reference(db, current_user.id, resume_id, resume_version_id)
    if resume is not None or version is not None:
        ref = version.id if version is not None else f"resume:{resume.id}"
        report = find_fit_report(db, user_id=current_user.id, job_id=job_id, resume_ref=ref)
        if report is not None:
            return fit_report_response(report)
    raise HTTPException(status_code=404, detail="Fit Report not found.")


def _get_job(db: Session, user_id: int, job_id: str):
    row = find_user_job(db, user_id, job_id, include_dismissed=True)
    if row is None:
        raise HTTPException(status_code=404, detail="Job not found in your workspace.")
    return row[0]


def _get_resume_reference(db: Session, user_id: int, resume_id: str | None, version_id: str | None):
    if version_id and resume_id:
        raise HTTPException(status_code=422, detail="Choose one resume or resume version.")
    if version_id:
        version = db.scalar(select(ResumeVersion).where(ResumeVersion.user_id == user_id, ResumeVersion.id == version_id))
        if version is None:
            raise HTTPException(status_code=404, detail="Resume version not found.")
        return None, version
    query = select(Resume).where(Resume.user_id == user_id)
    if resume_id:
        resume = db.scalar(query.where(Resume.id == resume_id))
        if resume is None:
            raise HTTPException(status_code=404, detail="Resume not found.")
    else:
        resume = db.scalar(query.order_by(Resume.created_at.desc(), Resume.id.desc()).limit(1))
    return resume, None
