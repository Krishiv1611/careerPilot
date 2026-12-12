from collections import Counter, defaultdict
from datetime import UTC, datetime, time, timedelta
from math import sqrt

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from config import get_settings
from models.application_event_model import ApplicationEvent
from models.application_model import Application
from models.match_model import MatchResult
from models.resume_version_model import ResumeVersion
from models.user_model import User
from services.email_service import send
from services.notification_service import notify
from services.reminder_service import _due_users, as_utc, get_preferences, unsubscribe_url, user_zone
from worker.queue import enqueue
from worker.registry import task


RESPONSE_STAGES = {"Assessment", "Interview", "Offer", "Rejected"}
STAGES = {"Saved": "saved", "Applied": "applied", "Interview": "interviews",
          "Offer": "offers", "Rejected": "rejected", "Ghosted": "ghosted"}
MIN_SAMPLE = 5


def wilson_interval(positive, total):
    proportion = positive / total
    z = 1.959963984540054
    denominator = 1 + z * z / total
    center = proportion + z * z / (2 * total)
    margin = z * sqrt((proportion * (1 - proportion) + z * z / (4 * total)) / total)
    return max(0, (center - margin) / denominator), min(1, (center + margin) / denominator)


def monday(day):
    return day - timedelta(days=day.weekday())


def last_complete_week(user, now=None):
    return monday((now or datetime.now(UTC)).astimezone(user_zone(user)).date()) - timedelta(days=7)


def _summarize(groups, responded, key_name, label=None):
    result = []
    for identifier, applications in sorted(groups.items(), key=lambda pair: (-len(pair[1]), str(pair[0] or ""))):
        total = len(applications)
        hits = sum(item in responded for item in applications)
        sufficient = total >= MIN_SAMPLE
        row = {key_name: identifier, "applied": total, "responses": hits,
               "rate": hits / total if sufficient else None, "ci": list(wilson_interval(hits, total)) if sufficient else None}
        if label:
            row["label"] = label(identifier)
        result.append(row)
    return result


def _gap_counts(db, user_id, start, end):
    gaps: dict[str, set[str]] = defaultdict(set)
    roles = set()
    rows = db.scalars(select(MatchResult).where(
        MatchResult.user_id == user_id, MatchResult.created_at >= start, MatchResult.created_at < end,
    ))
    for report in rows:
        roles.add(report.job_id)
        for skill in report.missing_must_haves or []:
            gaps[skill].add(report.job_id)
    if not roles:
        return []
    return [{"skill": skill, "share_of_matched_roles": len(jobs) / len(roles)}
            for skill, jobs in sorted(gaps.items(), key=lambda pair: (-len(pair[1]), pair[0]))[:5]]


def build_review(db, user, week_start_local, *, now=None):
    now = now or datetime.now(UTC)
    zone = user_zone(user)
    start = as_utc(datetime.combine(week_start_local, time.min, zone))
    end = as_utc(datetime.combine(week_start_local + timedelta(days=7), time.min, zone))
    reference = min(now, end)
    rows = db.scalars(select(ApplicationEvent).where(
        ApplicationEvent.user_id == user.id, ApplicationEvent.occurred_at >= start, ApplicationEvent.occurred_at < end,
        ApplicationEvent.kind.in_(["status_changed", "interview_round"]),
    ).order_by(ApplicationEvent.occurred_at, ApplicationEvent.id)).all()
    funnel_ids = {key: set() for key in (*STAGES.values(), "responses")}
    applied = {}
    for event in rows:
        status = event.to_status
        if status in STAGES:
            funnel_ids[STAGES[status]].add(event.application_id)
        if status == "Applied":
            applied[event.application_id] = event
        if event.from_status == "Applied" and status in RESPONSE_STAGES:
            funnel_ids["responses"].add(event.application_id)

    attributed = {
        event.application_id for event in rows
        if event.application_id in applied and event.id > applied[event.application_id].id
        and event.from_status == "Applied" and event.to_status in RESPONSE_STAGES
    }
    by_version = defaultdict(list)
    by_source = defaultdict(list)
    applications = db.scalars(select(Application).options(joinedload(Application.job)).where(Application.user_id == user.id))
    suggestions = []
    for application in applications:
        if event := applied.get(application.id):
            version_id = event.data.get("resume_version_id", application.resume_version_id)
            source = event.data.get("source_board") or (application.job.source if application.job else None) or "Unknown source"
            by_version[version_id].append(application.id)
            by_source[source].append(application.id)
        last_applied = next((event for event in reversed(application.events)
                             if event.to_status == "Applied" and as_utc(event.occurred_at) < reference), None)
        if application.status == "Applied" and last_applied and reference - as_utc(last_applied.occurred_at) >= timedelta(days=21):
            observed_response = any(
                event.id > last_applied.id and event.to_status in RESPONSE_STAGES for event in application.events
            )
            if not observed_response:
                funnel_ids["ghosted"].add(application.id)
                if application.job and len(suggestions) < 3:
                    suggestions.append(f"Follow up on {application.job.title} at {application.job.company}, or mark it as ghosted.")

    def version_label(identifier):
        version = db.get(ResumeVersion, identifier) if identifier else None
        return f"Resume · {version.created_at.date().isoformat()}" if version and version.created_at else "No linked version"

    return {
        "week": week_start_local.isoformat(),
        "funnel": {key: len(identifiers) for key, identifiers in funnel_ids.items()},
        "by_resume_version": _summarize(by_version, attributed, "version_id", version_label),
        "by_source": _summarize(by_source, attributed, "source"),
        "top_gaps": _gap_counts(db, user.id, start.replace(tzinfo=None), end.replace(tzinfo=None)),
        "next_week": suggestions,
    }


@task("review.weekly", schedule="every:1h")
def schedule_weekly_review(db, _payload):
    now = datetime.now(UTC)
    for user, day in _due_users(db, now, time(18)):
        if day.weekday() == 6:
            week = monday(day).isoformat()
            enqueue(db, "review.send", {"user_id": user.id, "week": week}, run_at=now,
                    dedupe_key=f"weekly-review:{user.session_subject}:{week}")


@task("review.send")
def send_weekly_review(db, payload):
    user = db.get(User, payload["user_id"])
    if not user:
        return
    week = datetime.fromisoformat(payload["week"]).date()
    review = build_review(db, user, week)
    if not any(review["funnel"].values()):
        return
    link = f"/review?week={week}"
    notify(db, user_id=user.id, kind="weekly_review", title="Weekly review ready", body=f"Your application activity for the week of {week}.",
           link=link, dedupe_key=f"weekly-in-app:{user.session_subject}:{week}")
    preferences = get_preferences(db, user.id)
    if user.email_verified_at and preferences.email_weekly:
        funnel = review["funnel"]
        text = "\n".join((
            f"Week of {week}", "", *(f"{key.title()}: {funnel[key]}" for key in ("applied", "responses", "interviews", "offers")),
            "", get_settings().frontend_url.rstrip("/") + link, "",
            f"Unsubscribe from weekly reviews: {unsubscribe_url(preferences, 'weekly')}",
        ))
        send(user.email, "Your CareerPilot weekly review", text,
             idempotency_key=f"careerpilot-weekly-{user.session_subject}-{week}")
