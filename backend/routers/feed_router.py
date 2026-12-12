from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from models.database import get_db
from models.resume_model import Resume
from services.fit_report_service import compute_fit_report, find_fit_report, fit_report_response
from services.index_search import fresh_jobs, index_results
from utils.auth import get_current_user


router = APIRouter(tags=["Fresh feed"])


def build_feed(db, user, days=7, limit=30):
    profile, jobs = fresh_jobs(db, user, days=days)
    if not jobs:
        return []
    recent = sorted(jobs.values(), key=lambda job: job.posted_at or job.first_seen_at, reverse=True)[:max(60, limit)]
    resume = db.scalar(select(Resume).where(Resume.user_id == user.id)
                       .order_by(Resume.created_at.desc()).limit(1))
    matches = []
    for job in recent:
        coverage = None
        if resume and resume.raw_text:
            report = find_fit_report(db, user_id=user.id, job_id=job.id, resume_ref=f"resume:{resume.id}")
            if not report:
                report = compute_fit_report(db, user=user, job=job, resume=resume)
            coverage = fit_report_response(report)["coverage"]
        matches.append((job, coverage))

    def rank(item):
        _, coverage = item
        return coverage["must_have_met"] / max(1, coverage["must_have_total"]) if coverage else 0

    ranked = sorted(matches, key=rank, reverse=True)[:limit]
    by_id = {job.id: coverage for job, coverage in ranked}
    rows = index_results(db, user.id, [job for job, _ in ranked], profile)
    return [{"job": row, "facts": row["facts"], "eligibility": row["eligibility"],
             "coverage": by_id[row["id"]], "first_seen_at": row["first_seen_at"], "sources": row["sources"]}
            for row in rows]


@router.get("/feed")
def get_feed(days: int = Query(7, ge=1, le=30), db=Depends(get_db), current_user=Depends(get_current_user)):
    items = build_feed(db, current_user, days)
    db.commit()
    return {"items": items}
