from datetime import UTC, date, datetime, time, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import joinedload

from config import get_settings
from models.application_model import Application
from models.notification_model import Notification
from models.user_model import User
from models.user_prefs_model import UserPrefs
from services.application_service import TERMINAL_APPLICATION_STATUSES
from services.email_service import send
from services.notification_service import notify
from services.pack_service import get_pack
from worker.queue import enqueue
from worker.registry import task


DEFAULT_ZONE = "Asia/Kolkata"
DUE_FIELDS = {"follow_up": "follow_up_at", "deadline": "deadline", "interview": "interview_at"}
DUE_LABELS = {"follow_up": "Follow up", "deadline": "Deadline", "interview": "Interview"}
UNSUBSCRIBE_FIELDS = {"reminders": "email_reminders", "digest": "email_digest", "weekly": "email_weekly"}


def user_zone(user):
    try:
        return ZoneInfo(user.timezone or DEFAULT_ZONE)
    except ZoneInfoNotFoundError:
        return ZoneInfo(DEFAULT_ZONE)


def as_utc(value):
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def utc_due_date(user, value):
    """Date-picker values are local midnights; store their UTC instants."""
    if value is None:
        return None
    return as_utc(value if value.tzinfo else value.replace(tzinfo=user_zone(user)))


def get_preferences(db, user_id):
    prefs = db.get(UserPrefs, user_id)
    if prefs is None:
        insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
        db.execute(insert(UserPrefs).values(user_id=user_id).on_conflict_do_nothing(index_elements=["user_id"]))
        prefs = db.get(UserPrefs, user_id)
    return prefs


def due_items(db, user, today_local: date, *, days=14):
    zone = user_zone(user)
    rows = db.scalars(select(Application).where(
        Application.user_id == user.id, Application.status.not_in(TERMINAL_APPLICATION_STATUSES | {"Rejected"}),
    ).options(joinedload(Application.job)))
    result = []
    for application in rows:
        for kind, field in DUE_FIELDS.items():
            value = getattr(application, field)
            if value is None:
                continue
            due_date = as_utc(value).astimezone(zone).date()
            if due_date > today_local + timedelta(days=days):
                continue
            job = application.job
            result.append({
                "kind": kind, "application_id": application.id, "title": job.title if job else "Application",
                "company": job.company if job else "", "date": due_date.isoformat(), "overdue": due_date < today_local,
            })
    return sorted(result, key=lambda item: (item["date"], item["kind"], item["application_id"]))


def unsubscribe_url(prefs, category):
    frontend = get_settings().frontend_url.rstrip("/")
    return f"{frontend}/api/email/unsubscribe/{prefs.unsubscribe_token}?category={category}"


def _due_users(db, now, cutoff):
    for user in db.scalars(select(User).order_by(User.id)):
        local = now.astimezone(user_zone(user))
        send_after = datetime.combine(local.date(), cutoff, local.tzinfo)
        if send_after <= local < send_after + timedelta(hours=1):
            yield user, local.date()


def schedule_reminders(db, now):
    for user, day in _due_users(db, now, time(7, 30)):
        enqueue(db, "reminders.send", {"user_id": user.id, "date": day.isoformat()},
                run_at=now, dedupe_key=f"reminders:{user.session_subject}:{day.isoformat()}")


def _jobs_line(item):
    name = " at ".join(part for part in (item["title"], item["company"]) if part)
    return f"{DUE_LABELS[item['kind']]} for {name} ({item['date']})."


def _follow_up_draft(db, item, application):
    date_applied = next((
        event.occurred_at.date().isoformat() for event in reversed(application.events) if event.to_status == "Applied"
    ), None)
    message = f"Hello, I'm following up on my application for {item['title']}."
    if date_applied:
        message += f" I applied on {date_applied}."
    pack = get_pack(db, application)
    if pack and pack.frozen_at and not pack.flags:
        line = next((line.strip() for line in pack.cover_letter.splitlines() if line.strip()), "")
        if line:
            message += f" {line}"
    message += " Thank you for your time."
    if application.recruiter_email:
        query = urlencode({"subject": f"Following up on {item['title']}", "body": message})
        message += f"\nmailto:{application.recruiter_email}?{query}"
    return message


@task("reminders.daily", schedule="every:1h")
def plan_reminders(db, _payload):
    schedule_reminders(db, datetime.now(UTC))


@task("reminders.send")
def deliver_reminders(db, payload):
    user = db.get(User, payload["user_id"])
    if user is None:
        return
    day = date.fromisoformat(payload["date"])
    items = due_items(db, user, day, days=0)
    if not items:
        return
    prefs = get_preferences(db, user.id)
    lines = []
    for item in items:
        headline = _jobs_line(item)
        kind = {"follow_up": "follow_up_due", "deadline": "deadline", "interview": "deadline"}[item["kind"]]
        notify(db, user_id=user.id, kind=kind, title=headline, body="Open the application to update its plan.",
               link=f"/applications?application={item['application_id']}",
               dedupe_key=f"{kind}:{item['kind']}:{user.id}:{item['application_id']}:{day}")
        lines.append(headline)
        if item["kind"] == "follow_up":
            lines.append(_follow_up_draft(db, item, db.get(Application, item["application_id"])))
    if user.email_verified_at and prefs.email_reminders:
        lines.extend([f"Workspace: {get_settings().frontend_url.rstrip('/')}/dashboard",
                      f"Unsubscribe from reminders: {unsubscribe_url(prefs, 'reminders')}"])
        send(user.email, "CareerPilot follow-up reminders", "\n\n".join(lines),
             idempotency_key=f"careerpilot-reminders-{user.session_subject}-{day}")


@task("digest.daily", schedule="every:1h")
def plan_digest(db, _payload):
    now = datetime.now(UTC)
    for user, day in _due_users(db, now, time(7, 30)):
        enqueue(db, "digest.send", {"user_id": user.id, "date": day.isoformat()}, run_at=now,
                dedupe_key=f"digest:{user.session_subject}:{day.isoformat()}")


@task("digest.send")
def deliver_digest(db, payload):
    user = db.get(User, payload["user_id"])
    if not user or not user.email_verified_at:
        return
    prefs = get_preferences(db, user.id)
    if not prefs.email_digest:
        return
    day = date.fromisoformat(payload["date"])
    cutoff = datetime.combine(day - timedelta(days=1), time(7, 30), user_zone(user))
    notes = db.scalars(select(Notification).where(
        Notification.user_id == user.id, Notification.kind == "new_matches", Notification.created_at >= cutoff,
    ).order_by(Notification.created_at.desc()).limit(10)).all()
    if notes:
        base = get_settings().frontend_url.rstrip("/")
        content = "\n\n".join([*(f"{note.title}\n{base}{note.link}" for note in notes),
                               f"Unsubscribe from job digests: {unsubscribe_url(prefs, 'digest')}"])
        send(user.email, "CareerPilot saved search digest", content,
             idempotency_key=f"careerpilot-digest-{user.session_subject}-{day}")
