from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update

from models.database import get_db
from models.notification_model import Notification
from models.saved_search_model import SavedSearch
from models.user_model import User
from utils.auth import get_current_user


router = APIRouter(tags=["Workspace notifications"])
MAX_SAVED_SEARCHES = 10


class SavedQuery(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    role: str = Field(min_length=1, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    employment_type: str | None = Field(default=None, max_length=80)
    posted_within_days: int | None = Field(default=None, ge=1, le=365)


class SavedSearchRequest(BaseModel):
    query: SavedQuery
    alert: bool = True


def _search_data(search):
    return {"id": search.id, "query": search.query, "alert": search.alert, "created_at": search.created_at}


@router.get("/saved-searches")
def list_saved_searches(db=Depends(get_db), user=Depends(get_current_user)):
    rows = db.scalars(select(SavedSearch).where(SavedSearch.user_id == user.id)
                     .order_by(SavedSearch.created_at.desc(), SavedSearch.id)).all()
    return {"items": [_search_data(row) for row in rows]}


@router.post("/saved-searches")
def add_saved_search(request: SavedSearchRequest, db=Depends(get_db), user=Depends(get_current_user)):
    db.execute(select(User.id).where(User.id == user.id).with_for_update()).one()
    rows = db.scalars(select(SavedSearch).where(SavedSearch.user_id == user.id)).all()
    query = request.query.model_dump()
    normalized = {field: value.casefold() if isinstance(value, str) else value for field, value in query.items()}
    existing = next((row for row in rows if normalized == {
        field: value.casefold() if isinstance(value, str) else value for field, value in row.query.items()
    }), None)
    if existing:
        existing.alert = request.alert
        record = existing
    elif len(rows) >= MAX_SAVED_SEARCHES:
        raise HTTPException(status_code=409, detail="You can save up to 10 searches.")
    else:
        record = SavedSearch(user_id=user.id, query=query, alert=request.alert)
        db.add(record)
    db.commit()
    return _search_data(record)


@router.delete("/saved-searches/{identifier}", status_code=204)
def delete_saved_search(identifier: str, db=Depends(get_db), user=Depends(get_current_user)):
    row = db.scalar(select(SavedSearch).where(SavedSearch.id == identifier, SavedSearch.user_id == user.id))
    if not row:
        raise HTTPException(status_code=404, detail="Saved search not found.")
    db.delete(row)
    db.commit()


@router.get("/notifications")
def list_notifications(unread: bool = False, db=Depends(get_db), user=Depends(get_current_user)):
    query = select(Notification).where(Notification.user_id == user.id)
    unread_count = db.scalar(select(func.count(Notification.id))
                             .where(Notification.user_id == user.id, Notification.read_at.is_(None)))
    if unread:
        query = query.where(Notification.read_at.is_(None))
    rows = db.scalars(query.order_by(Notification.created_at.desc(), Notification.id).limit(50))
    return {"unread_count": unread_count, "items": [{
        "id": note.id, "kind": note.kind, "title": note.title, "body": note.body,
        "link": note.link, "read_at": note.read_at, "created_at": note.created_at,
    } for note in rows]}


@router.post("/notifications/read-all")
def read_all(db=Depends(get_db), user=Depends(get_current_user)):
    db.execute(update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
               .values(read_at=datetime.now(UTC)))
    db.commit()
    return {"unread_count": 0}


@router.post("/notifications/{identifier}/read")
def read_one(identifier: str, db=Depends(get_db), user=Depends(get_current_user)):
    record = db.scalar(select(Notification).where(Notification.id == identifier, Notification.user_id == user.id))
    if not record:
        raise HTTPException(status_code=404, detail="Notification not found.")
    record.read_at = record.read_at or datetime.now(UTC)
    db.commit()
    return {"id": record.id, "read_at": record.read_at}
