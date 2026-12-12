from datetime import datetime, timedelta, timezone

from models.application_event_model import ApplicationEvent


ALLOWED_TRANSITIONS = {
    "Saved": {"Preparing", "Applied", "Withdrawn"},
    "Preparing": {"Saved", "Applied", "Withdrawn"},
    "Applied": {"Saved", "Preparing", "Assessment", "Interview", "Offer", "Rejected", "Ghosted", "Withdrawn"},
    "Assessment": {"Interview", "Offer", "Rejected", "Ghosted", "Withdrawn"},
    "Interview": {"Assessment", "Interview", "Offer", "Rejected", "Ghosted", "Withdrawn"},
    "Offer": {"Accepted", "Declined", "Rejected"},
    "Accepted": set(),
    "Declined": {"Offer"},
    "Rejected": {"Saved", "Preparing", "Applied"},
    "Ghosted": {"Interview", "Assessment", "Rejected", "Applied"},
    "Withdrawn": {"Saved", "Preparing", "Applied"},
}
TERMINAL_APPLICATION_STATUSES = {"Accepted", "Declined", "Rejected", "Ghosted", "Withdrawn"}


def build_new_application(job_id, resume_id=None, confirmed=False, resume_version_id=None):
    if not confirmed:
        raise ValueError("Confirm before adding this job to Applications.")

    application = {
        "job_id": job_id,
        "resume_id": resume_id,
        "status": "Saved",
        "status_source": "user",
        "timeline": [_timeline_event("Saved", "user")],
    }
    if resume_version_id:
        application["resume_version_id"] = resume_version_id
    return application


def change_status(current_status, new_status, source="user", *, follow_up_at=None, now=None):
    if current_status not in ALLOWED_TRANSITIONS:
        raise ValueError(f"Unknown current status: {current_status}")

    if new_status not in ALLOWED_TRANSITIONS[current_status]:
        raise ValueError(f"Cannot move an application from {current_status} to {new_status}.")

    now = now or datetime.now(timezone.utc)
    event = _timeline_event(new_status, source, now=now)
    if current_status == new_status == "Interview":
        event["event"] = "interview_round"
    changes = {
        "status": new_status,
        "status_source": source,
        "timeline_event": event,
    }
    if new_status == "Applied" and follow_up_at is None:
        changes["follow_up_at"] = now + timedelta(days=7)
    return changes


def _timeline_event(status, source, *, now=None):
    return {
        "status": status,
        "source": source,
        "created_at": (now or datetime.now(timezone.utc)).isoformat(),
    }


def record_event(db, application, kind, *, occurred_at=None, from_status=None, to_status=None, **data):
    event = ApplicationEvent(
        application=application, user_id=application.user_id, kind=kind, from_status=from_status, to_status=to_status,
        data=data, occurred_at=occurred_at or datetime.now(timezone.utc),
    )
    db.add(event)
    return event
