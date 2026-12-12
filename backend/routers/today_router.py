from collections import Counter
from datetime import UTC, datetime, time, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from models.application_event_model import ApplicationEvent
from models.application_model import Application
from models.database import get_db
from models.job_model import Job
from models.resume_model import Resume
from models.resume_version_model import ResumeVersion
from models.user_job_model import UserJob
from models.user_model import User
from services.index_search import fresh_jobs
from services.reminder_service import as_utc, user_zone
from services.today_service import application_schedule, build_queue
from services.weekly_review_service import last_complete_week
from utils.auth import get_current_user


router = APIRouter(prefix="/today", tags=["Today"])


def _review_ready(db, user, now):
    week = last_complete_week(user, now)
    zone = user_zone(user)
    start = as_utc(datetime.combine(week, time.min, zone))
    end = as_utc(datetime.combine(week + timedelta(days=7), time.min, zone))
    return db.scalar(select(ApplicationEvent.id).where(
        ApplicationEvent.user_id == user.id, ApplicationEvent.occurred_at >= start, ApplicationEvent.occurred_at < end,
        ApplicationEvent.kind == "status_changed",
    ).limit(1)) is not None


@router.get("")
def get_today(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    now = datetime.now(UTC)
    applications = db.query(Application).options(joinedload(Application.job)).filter(
        Application.user_id == current_user.id
    ).order_by(Application.created_at.desc()).all()
    resume_count = db.query(Resume).filter(Resume.user_id == current_user.id).count()
    job_count = db.query(UserJob).filter(UserJob.user_id == current_user.id, UserJob.state != "dismissed").count()
    draft_version_count = db.query(ResumeVersion).filter(
        ResumeVersion.user_id == current_user.id, ResumeVersion.approval_status == "draft",
    ).count()
    saved_jobs = [
        {"job_id": job.id, "title": job.title, "company": job.company, "days_open": (job.signals or {}).get("days_open")}
        for job in db.scalars(select(Job).join(UserJob, UserJob.job_id == Job.id).where(
            UserJob.user_id == current_user.id, UserJob.state == "saved", Job.closed_at.is_(None),
        ))
    ]
    _, fresh = fresh_jobs(db, current_user, first_seen_since=now - timedelta(days=1),
                          exclude_states=("dismissed", "saved", "discovered"))

    records = [
        {
            "id": application.id,
            "job_id": application.job_id,
            "status": application.status,
            "follow_up_at": application.follow_up_at,
            "deadline": application.deadline,
            "interview_at": application.interview_at,
            "next_action": application.next_action,
            "job_title": application.job.title if application.job else None,
            "company": application.job.company if application.job else None,
        }
        for application in applications
    ]
    return {
        "queue": build_queue(applications=records, saved_jobs=saved_jobs, fresh_count=len(fresh),
                             resume_count=resume_count, job_count=job_count,
                             draft_version_count=draft_version_count, now=now),
        "upcoming": application_schedule(records, now=now),
        "fresh_count": len(fresh),
        "pipeline": dict(Counter(application.status for application in applications)),
        "review_ready": _review_ready(db, current_user, now),
    }
