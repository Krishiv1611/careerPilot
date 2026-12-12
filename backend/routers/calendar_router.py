from datetime import UTC, datetime
from secrets import token_urlsafe
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from models.database import get_db
from models.user_model import User
from models.user_prefs_model import UserPrefs
from services.reminder_service import DUE_LABELS, UNSUBSCRIBE_FIELDS, due_items, get_preferences, user_zone
from utils.auth import get_current_user


router = APIRouter(tags=["Calendar and email preferences"])
PRIVATE_HEADERS = {"Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer"}


class PreferenceUpdate(BaseModel):
    timezone: str | None = Field(default=None, max_length=64)
    email_digest: bool | None = None
    email_reminders: bool | None = None
    email_weekly: bool | None = None


def _preferences(user, prefs):
    return {
        "timezone": user.timezone, "email_digest": prefs.email_digest, "email_reminders": prefs.email_reminders,
        "email_weekly": prefs.email_weekly, "calendar_path": f"/calendar/{prefs.calendar_token}.ics",
    }


@router.get("/preferences")
def read_preferences(response: Response, db=Depends(get_db), user=Depends(get_current_user)):
    prefs = get_preferences(db, user.id)
    db.commit()
    response.headers.update(PRIVATE_HEADERS)
    return _preferences(user, prefs)


@router.patch("/preferences")
def update_preferences(request: PreferenceUpdate, response: Response, db=Depends(get_db), user=Depends(get_current_user)):
    prefs = get_preferences(db, user.id)
    changes = request.model_dump(exclude_unset=True, exclude_none=True)
    timezone = changes.pop("timezone", None)
    if timezone is not None:
        try:
            user.timezone = ZoneInfo(timezone).key
        except (ValueError, ZoneInfoNotFoundError) as error:
            raise HTTPException(status_code=422, detail="Enter a valid time zone, such as Asia/Kolkata.") from error
    for key, value in changes.items():
        setattr(prefs, key, value)
    db.commit()
    response.headers.update(PRIVATE_HEADERS)
    return _preferences(user, prefs)


@router.post("/calendar/rotate")
def rotate_calendar(response: Response, db=Depends(get_db), user=Depends(get_current_user)):
    prefs = get_preferences(db, user.id)
    prefs.calendar_token = token_urlsafe(32)
    db.commit()
    response.headers.update(PRIVATE_HEADERS)
    return _preferences(user, prefs)


def _ics_text(text):
    return text.replace("\\", "\\\\").replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


def _fold(line):
    part = ""
    width = 0
    chunks = []
    for character in line:
        size = len(character.encode("utf-8"))
        if width + size > 75:
            chunks.append(part)
            part = " "
            width = 1
        part += character
        width += size
    chunks.append(part)
    return "\r\n".join(chunks)


def calendar_contents(items, now):
    parts = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CareerPilot//Application calendar//EN",
             "CALSCALE:GREGORIAN", "X-WR-CALNAME:CareerPilot"]
    for item in items:
        summary = f"{DUE_LABELS[item['kind']]} · {item['title']}"
        if item["company"]:
            summary += f" at {item['company']}"
        parts.extend([
            "BEGIN:VEVENT", f"UID:{item['kind']}-{item['application_id']}@careerpilot",
            f"DTSTAMP:{now:%Y%m%dT%H%M%SZ}", "DTSTART;VALUE=DATE:" + item["date"].replace("-", ""),
            f"SUMMARY:{_ics_text(summary)}", "END:VEVENT",
        ])
    parts.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in parts) + "\r\n"


@router.get("/calendar/{token}.ics")
def calendar(token: str, db=Depends(get_db)):
    user = db.scalar(select(User).join(UserPrefs, UserPrefs.user_id == User.id).where(UserPrefs.calendar_token == token))
    if user is None:
        raise HTTPException(status_code=404, detail="Calendar not found.", headers=PRIVATE_HEADERS)
    now = datetime.now(UTC)
    items = due_items(db, user, now.astimezone(user_zone(user)).date(), days=180)
    return Response(calendar_contents(items, now), media_type="text/calendar", headers=PRIVATE_HEADERS)


@router.get("/email/unsubscribe/{token}", response_class=HTMLResponse)
@router.post("/email/unsubscribe/{token}", response_class=HTMLResponse)
def unsubscribe(token: str, category: str, db=Depends(get_db)):
    prefs = db.scalar(select(UserPrefs).where(UserPrefs.unsubscribe_token == token))
    field = UNSUBSCRIBE_FIELDS.get(category)
    if not prefs or not field:
        raise HTTPException(status_code=404, detail="Unsubscribe link not found.", headers=PRIVATE_HEADERS)
    setattr(prefs, field, False)
    db.commit()
    return HTMLResponse("<!doctype html><html lang='en'><title>Unsubscribed</title><h1>Unsubscribed</h1>"
                        "<p>You can change email preferences from CareerPilot Settings.</p></html>", headers=PRIVATE_HEADERS)
