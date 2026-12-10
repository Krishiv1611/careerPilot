from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from models.database import get_db
from models.growth_priority_model import GrowthPriority
from models.resume_version_model import ResumeVersion
from models.user_model import User
from services.growth_blueprint_database import get_skill_blueprint
from services.growth_service import (
    build_growth_plan,
    complete_growth_priority,
    verify_github_growth_submission,
)
from utils.auth import get_current_user


router = APIRouter(prefix="/growth", tags=["Growth"])


class GrowthCompletionRequest(BaseModel):
    evidence_url: str | None = Field(default=None, max_length=2_048)
    external_confirmation: bool = False


class RepoVerificationRequest(BaseModel):
    repo_url: str = Field(max_length=2_048)
    skill: str = Field(max_length=100)


@router.get("/plan")
def get_growth_plan(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    priorities = _growth_priorities(db, current_user.id)
    return _plan_response(priorities, len(_growth_inputs(db, current_user.id)))


@router.post("/plan/refresh")
def refresh_growth_plan(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Serialize materialization per user while keeping reads side-effect-free.
    db.scalar(select(User.id).where(User.id == current_user.id).with_for_update())
    inputs = _growth_inputs(db, current_user.id)
    proposed = build_growth_plan(inputs.values())
    existing = _growth_priorities(db, current_user.id, lock=True)
    by_skill = _canonical_priorities(existing)
    selected = []
    for proposal in proposed:
        key = proposal["skill_key"]
        priority = by_skill.get(key)
        if priority is None:
            priority = GrowthPriority(id=str(uuid4()), user_id=current_user.id, skill=proposal["skill"], skill_key=key, status="active")
            db.add(priority)
        if priority.status != "completed":
            priority.status = "active"
            priority.job_count = proposal["job_count"]
            priority.next_action = proposal["next_action"]
            priority.completion_rule = proposal["completion_rule"]
            priority.blueprint_title = proposal["blueprint_title"]
        selected.append(priority)

    active_ids = {priority.id for priority in selected}
    for priority in existing:
        if priority.status == "active" and priority.id not in active_ids:
            priority.status = "archived"
    result = _plan_response([*selected, *(priority for priority in existing if priority.status == "completed")], len(inputs))
    db.commit()
    return result


def _growth_inputs(db: Session, user_id: int) -> dict:
    versions = db.execute(select(ResumeVersion.job_id, ResumeVersion.job_description, ResumeVersion.missing_skills)
                          .where(ResumeVersion.user_id == user_id)
                          .order_by(ResumeVersion.created_at.desc(), ResumeVersion.id.desc()))
    latest = {}
    for job_id, description, missing in versions:
        target = ("job", job_id) if job_id else ("description", " ".join((description or "").split()).casefold())
        if target[1]:
            latest.setdefault(target, {"missing_skills": missing or []})
    return latest


def _growth_priorities(db: Session, user_id: int, *, lock: bool = False) -> list[GrowthPriority]:
    query = select(GrowthPriority).where(GrowthPriority.user_id == user_id).order_by(
        case((GrowthPriority.status == "completed", 0), (GrowthPriority.status == "active", 1), else_=2),
        GrowthPriority.job_count.desc(), GrowthPriority.updated_at.desc(), GrowthPriority.id,
    )
    return list(db.scalars(query.with_for_update() if lock else query))


def _canonical_priorities(priorities: list[GrowthPriority]) -> dict:
    by_skill = {}
    for priority in priorities:
        by_skill.setdefault(priority.skill_key, priority)
    return by_skill


def _plan_response(priorities: list[GrowthPriority], source_count: int) -> dict:
    visible = [priority for priority in priorities if priority.status in {"active", "completed"}]
    ordered = sorted(_canonical_priorities(visible).values(),
                     key=lambda priority: (priority.status == "completed", -priority.job_count, priority.skill_key))
    return {
        "priorities": [_priority_response(priority) for priority in ordered],
        "evidence_source_count": source_count,
    }


@router.get("/blueprints/{skill}")
def get_blueprint_for_skill(skill: str, current_user: User = Depends(get_current_user)):
    blueprint = get_skill_blueprint(skill)
    if not blueprint:
        raise HTTPException(status_code=404, detail=f"No curated blueprint found for '{skill}'.")
    return blueprint


@router.post("/verify-repo")
def verify_repository_evidence(
    request: RepoVerificationRequest,
    current_user: User = Depends(get_current_user),
):
    result = verify_github_growth_submission(request.repo_url, request.skill)
    return result


@router.post("/priorities/{priority_id}/complete")
def complete_priority(
    priority_id: str,
    request: GrowthCompletionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    priority = db.query(GrowthPriority).filter(
        GrowthPriority.id == priority_id,
        GrowthPriority.user_id == current_user.id,
    ).first()
    if not priority:
        raise HTTPException(status_code=404, detail="Growth priority not found.")
    if priority.status == "completed":
        return _priority_response(priority)

    try:
        completion = complete_growth_priority(
            evidence_url=request.evidence_url or "",
            external_confirmation=request.external_confirmation,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    priority.status = completion["status"]
    priority.completion_source = completion["completion_source"]
    priority.evidence_url = completion["evidence_url"]
    priority.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(priority)
    return _priority_response(priority)


def _priority_response(priority):
    blueprint = get_skill_blueprint(priority.skill_key)
    return {
        "id": priority.id,
        "skill": priority.skill,
        "skill_key": priority.skill_key,
        "job_count": priority.job_count,
        "blueprint_title": blueprint["title"] if blueprint else None,
        "blueprint_available": blueprint is not None,
        "next_action": priority.next_action,
        "completion_rule": priority.completion_rule,
        "status": priority.status,
        "completion_source": priority.completion_source,
        "evidence_url": priority.evidence_url,
        "completed_at": priority.completed_at,
    }
