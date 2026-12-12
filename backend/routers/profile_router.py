from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from models.candidate_profile_model import CandidateProfile
from models.database import get_db
from models.resume_model import Resume
from models.user_model import User
from services.candidate_profile_service import build_profile_data
from utils.auth import get_current_user


router = APIRouter(prefix="/profile", tags=["Candidate profile"])


ProfileValue = Annotated[str, Field(max_length=120)]


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    target_roles: list[ProfileValue] = Field(default_factory=list, max_length=10)
    preferred_locations: list[ProfileValue] = Field(default_factory=list, max_length=10)
    employment_types: list[ProfileValue] = Field(default_factory=list, max_length=10)
    graduation_year: int | None = Field(default=None, ge=2015, le=2035)
    degree: ProfileValue | None = None
    country: ProfileValue | None = None


@router.get("")
def get_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = db.query(CandidateProfile).filter(
        CandidateProfile.user_id == current_user.id
    ).first()
    resumes = db.query(Resume).filter(Resume.user_id == current_user.id).all()
    result = build_profile_data(resumes, profile)
    result["id"] = profile.id if profile else None
    return result


@router.put("")
@router.patch("")
def update_profile(
    request: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    changes = {
        field: _clean_values(value) if isinstance(value, list) else (value or None)
        for field, value in request.model_dump(exclude_unset=True).items()
    }
    if not changes:
        return get_profile(db, current_user)
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    changes["updated_at"] = datetime.now(timezone.utc)
    query = insert(CandidateProfile).values(id=str(uuid4()), user_id=current_user.id, **changes)
    db.execute(query.on_conflict_do_update(index_elements=[CandidateProfile.user_id], set_=changes))
    db.commit()
    return get_profile(db, current_user)


def _clean_values(values):
    unique = {}
    for value in values:
        cleaned = value.strip()
        if cleaned:
            unique.setdefault(cleaned.casefold(), cleaned)
    return list(unique.values())
