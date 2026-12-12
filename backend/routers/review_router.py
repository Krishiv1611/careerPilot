from datetime import date

from fastapi import APIRouter, Depends

from models.database import get_db
from services.weekly_review_service import build_review, last_complete_week, monday
from utils.auth import get_current_user


router = APIRouter(tags=["Weekly review"])


@router.get("/review")
def read_review(week: date | None = None, db=Depends(get_db), user=Depends(get_current_user)):
    return build_review(db, user, monday(week) if week else last_complete_week(user))
