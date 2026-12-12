from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from services.application_service import TERMINAL_APPLICATION_STATUSES


QUEUE_LIMIT = 3
INTERVIEW_WINDOW = timedelta(days=3)
DEADLINE_WINDOW = timedelta(days=1)
CLOSING_RISK_DAYS = 30
FRESH_MINIMUM = 3
UPCOMING_WINDOW = timedelta(days=14)
PRE_SUBMIT_STATUSES = {"Saved", "Preparing"}


def build_queue(*, applications, saved_jobs, fresh_count, resume_count, job_count, draft_version_count, now=None):
    """Rank at most three actions from recorded data, most urgent first."""
    now = _as_utc(now or datetime.now(timezone.utc))
    active = [item for item in applications if item.get("status") not in TERMINAL_APPLICATION_STATUSES]
    queue = []

    overdue = sorted((item for item in active if item.get("follow_up_at") and _as_utc(item["follow_up_at"]) <= now),
                     key=lambda item: _as_utc(item["follow_up_at"]))
    for item in overdue:
        queue.append(_item("follow_up", f"Follow up: {_label(item)}",
                           item.get("next_action") or "Your follow-up date has passed.",
                           "Open application", _application_path(item)))

    interviews = sorted((item for item in active if item.get("interview_at")
                         and now <= _as_utc(item["interview_at"]) <= now + INTERVIEW_WINDOW),
                        key=lambda item: _as_utc(item["interview_at"]))
    for item in interviews:
        when = _as_utc(item["interview_at"]).date().isoformat()
        queue.append(_item("prepare_interview", f"Prepare for {_label(item)}", f"Interview scheduled for {when}.",
                           "Open application", _application_path(item)))

    deadlines = sorted((item for item in active if item.get("status") in PRE_SUBMIT_STATUSES and item.get("deadline")
                        and now <= _as_utc(item["deadline"]) <= now + DEADLINE_WINDOW),
                       key=lambda item: _as_utc(item["deadline"]))
    for item in deadlines:
        queue.append(_item("apply", f"Apply: {_label(item)}", "The application deadline is within 24 hours.",
                           "Open application", _application_path(item)))

    applied_jobs = {item.get("job_id") for item in applications if item.get("job_id")}
    at_risk = sorted((job for job in saved_jobs if job["job_id"] not in applied_jobs
                      and (job.get("days_open") or 0) >= CLOSING_RISK_DAYS),
                     key=lambda job: -job["days_open"])
    if at_risk:
        job = at_risk[0]
        queue.append(_item("apply", f"Apply: {job['title']} at {job['company']}",
                           f"Open for {job['days_open']} days; long-open postings tend to close soon.",
                           "Review job", f"/jobs?{urlencode({'view': 'saved', 'job': job['job_id']})}"))

    if fresh_count >= FRESH_MINIMUM:
        queue.append(_item("review_fresh", f"{fresh_count} new roles for your targets",
                           "Fresh postings from employer boards that match your target roles.", "See fresh roles", "/jobs"))

    queue.extend(_fallbacks(active, queue, resume_count, job_count, draft_version_count))
    return queue[:QUEUE_LIMIT]


def _fallbacks(active, queue, resume_count, job_count, draft_version_count):
    if resume_count == 0:
        yield _item("onboarding", "Set up your workspace",
                    "Add a resume, LinkedIn text or GitHub username so CareerPilot can find roles you qualify for.",
                    "Get started", "/welcome")
        return
    if draft_version_count:
        yield _item("resume_review", "Resume draft waiting",
                    "Accept or reject every proposed line before downloading your tailored resume.",
                    "Review draft", "/profile/tailor")
    queued = {item["action"]["href"] for item in queue}
    planned = next((item for item in active if item.get("next_action") and _application_path(item) not in queued), None)
    if planned:
        yield _item("application_action", f"Next step: {_label(planned)}", planned["next_action"],
                    "Open application", _application_path(planned))
    if job_count == 0:
        yield _item("find_jobs", "Find a relevant role", "Search the employer index by role and location.",
                    "Find jobs", "/jobs")
    elif not queue and not draft_version_count and not planned:
        yield _item("growth", "Build stronger evidence",
                    "Use recurring job gaps to choose one small project or proof.", "Open Growth", "/profile#growth")


def _item(kind, title, reason, label, href):
    return {"kind": kind, "title": title, "reason": reason, "action": {"label": label, "href": href}}


def _label(application):
    return " at ".join(filter(None, (application.get("job_title"), application.get("company")))) or "your application"


def application_schedule(applications, now=None):
    """Dated entries for active applications: overdue ones plus the next 14 days."""
    horizon = (_as_utc(now or datetime.now(timezone.utc)) + UPCOMING_WINDOW).date()
    entries = []
    for application in applications:
        if application["status"] in TERMINAL_APPLICATION_STATUSES:
            continue
        for field, label in (("deadline", "Deadline"), ("follow_up_at", "Follow-up"), ("interview_at", "Interview")):
            if (value := application.get(field)) and _as_utc(value).date() <= horizon:
                entries.append({
                    "id": f"{application['id']}-{field}",
                    "date": _as_utc(value).date().isoformat(),
                    "title": _label(application) if application.get("job_title") or application.get("company") else "Application",
                    "label": label,
                    "path": _application_path(application),
                })
    return sorted(entries, key=lambda entry: (entry["date"], entry["title"], entry["id"]))


def _application_path(application):
    if application_id := application.get("id"):
        return f"/applications?{urlencode({'application': application_id})}"
    return "/applications"


def _as_utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
