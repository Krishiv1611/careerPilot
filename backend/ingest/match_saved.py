from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from sqlalchemy import exists, select

from models.application_model import Application
from models.background_job_model import BackgroundJob
from models.job_model import Job
from models.notification_model import Notification
from models.saved_search_model import SavedSearch
from models.user_job_model import UserJob
from services.index_search import search_index
from services.notification_service import notify
from worker.queue import enqueue
from worker.registry import task


def match_saved(db, start: datetime, now: datetime) -> int:
    messages = 0
    for search in db.scalars(select(SavedSearch).where(SavedSearch.alert.is_(True))):
        query = search.query
        dedupe = f"saved-search:{search.id}:{start.isoformat()}"
        if db.scalar(select(Notification.id).where(Notification.dedupe_key == dedupe)):
            continue
        dismissed = set(db.scalars(select(UserJob.job_id).where(
            UserJob.user_id == search.user_id, UserJob.state == "dismissed",
        )))
        jobs = search_index(db, query, posted_within_days=query.get("posted_within_days"), first_seen_since=start)
        matches = [job for job in jobs if job.id not in dismissed]
        if not matches:
            continue
        count = len(matches)
        body = f"{count} new {'posting' if count == 1 else 'postings'} matched your saved search."
        params = urlencode({field: value for field, value in query.items() if value is not None})
        messages += notify(db, user_id=search.user_id, kind="new_matches", title=f"New matches for {query['role']}",
                           body=body, link=f"/jobs?{params}", dedupe_key=dedupe, now=now)

    closed = db.execute(select(UserJob, Job).join(Job, UserJob.job_id == Job.id).where(
        UserJob.state == "saved", Job.closed_at >= start, ~exists().where(
            Application.user_id == UserJob.user_id, Application.job_id == Job.id,
        ),
    ))
    for saved, job in closed:
        dedupe = f"saved-closed:{saved.user_id}:{job.id}:{job.closed_at.isoformat()}"
        messages += notify(db, user_id=saved.user_id, kind="saved_job_closed",
                           title=f"{job.title} at {job.company} closed",
                           body="The employer removed this posting from its public board.",
                           link=f"/jobs?{urlencode({'job': job.id})}", dedupe_key=dedupe, now=now)
    return messages


@task("alerts.match_saved", schedule="every:6h")
def match_saved_job(db, payload):
    window = payload["period_start"]
    now = datetime.now(UTC)
    pending = db.scalar(select(BackgroundJob.id).where(
        BackgroundJob.kind.in_(["ingest.sync_all", "ingest.sync_company"]),
        BackgroundJob.status.in_(["queued", "running"]),
        BackgroundJob.dedupe_key.endswith(f":{window}"),
    ).limit(1))
    if pending:
        next_attempt = now.replace(second=0, microsecond=0) + timedelta(minutes=1)
        enqueue(db, "alerts.match_saved", payload, run_at=next_attempt,
                dedupe_key=f"alerts-wait:{window}:{next_attempt.isoformat()}")
        return
    match_saved(db, datetime.fromisoformat(window), now)
