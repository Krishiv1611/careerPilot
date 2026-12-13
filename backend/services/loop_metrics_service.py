"""Read-only loop metrics: weekly active appliers and follow-up completion.

Definitions: docs/superpowers/specs/2026-12-14-loop-metrics-design.md
"""
from collections import defaultdict
from datetime import datetime, time, timedelta

from sqlalchemy import select

from models.application_event_model import ApplicationEvent
from models.user_model import User
from services.application_service import TERMINAL_APPLICATION_STATUSES
from services.reminder_service import as_utc, user_zone
from services.weekly_review_service import MIN_SAMPLE, monday, wilson_interval


COMPLETION_GRACE = timedelta(days=7)
KINDS = ("status_changed", "follow_up_set", "follow_up_done")


def _window(user, week):
    zone = user_zone(user)
    start = as_utc(datetime.combine(week, time.min, zone))
    return start, as_utc(datetime.combine(week + timedelta(days=7), time.min, zone))


def _events_by_user(db):
    rows = db.scalars(select(ApplicationEvent).where(ApplicationEvent.kind.in_(KINDS))
                      .order_by(ApplicationEvent.occurred_at, ApplicationEvent.id))
    grouped = defaultdict(list)
    for event in rows:
        grouped[event.user_id].append(event)
    return grouped


def _after(first, second):
    """True when event `second` happened after event `first` (ties broken by insertion order)."""
    return (as_utc(second.occurred_at), second.id) > (as_utc(first.occurred_at), first.id)


def weekly_active_appliers(db, week_start):
    week = monday(week_start)
    events = _events_by_user(db)
    active = 0
    for user in db.scalars(select(User)):
        start, end = _window(user, week)
        if any(event.kind == "status_changed" and event.to_status == "Applied"
               and start <= as_utc(event.occurred_at) < end for event in events.get(user.id, [])):
            active += 1
    return active


def _follow_ups_for_application(events, start, end):
    """Yield one bool per follow-up due in [start, end): whether it was completed in time."""
    sets = [event for event in events if event.kind == "follow_up_set"]
    for index, scheduled in enumerate(sets):
        if not (scheduled.data or {}).get("date"):
            continue
        due = as_utc(datetime.fromisoformat(scheduled.data["date"]))
        if not start <= due < end:
            continue
        done = next((event for event in events if event.kind == "follow_up_done" and _after(scheduled, event)), None)
        replaced = sets[index + 1] if index + 1 < len(sets) else None
        if replaced and as_utc(replaced.occurred_at) < due and not (done and _after(done, replaced)):
            continue
        status = next((event.to_status for event in reversed(events)
                       if event.kind == "status_changed" and as_utc(event.occurred_at) <= due), None)
        if status in TERMINAL_APPLICATION_STATUSES:
            continue
        # A completion credits only the date that was current when it happened.
        credited = done and (replaced is None or _after(done, replaced))
        yield bool(credited and as_utc(done.occurred_at) <= due + COMPLETION_GRACE)


def follow_up_completion(db, week_start):
    week = monday(week_start)
    events = _events_by_user(db)
    outcomes = []
    for user in db.scalars(select(User)):
        start, end = _window(user, week)
        per_application = defaultdict(list)
        for event in events.get(user.id, []):
            per_application[event.application_id].append(event)
        for application_events in per_application.values():
            outcomes.extend(_follow_ups_for_application(application_events, start, end))
    due, completed = len(outcomes), sum(outcomes)
    sufficient = due >= MIN_SAMPLE
    return {"due": due, "completed": completed,
            "rate": completed / due if sufficient else None,
            "ci": list(wilson_interval(completed, due)) if sufficient else None}


def loop_metrics(db, week_start):
    week = monday(week_start)
    return {"week": week.isoformat(), "weekly_active_appliers": weekly_active_appliers(db, week),
            "follow_ups": follow_up_completion(db, week)}
