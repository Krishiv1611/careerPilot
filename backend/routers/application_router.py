from datetime import datetime, time, timedelta, timezone
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from models.application_model import Application
from models.application_pack_model import ApplicationPack
from models.database import get_db
from models.job_model import Job
from models.resume_model import Resume
from models.resume_version_model import ResumeVersion
from models.schemas import (
    ApplicationCreateModel,
    ApplicationDetailsUpdateModel,
    ApplicationResumeLinkModel,
    ApplicationResponseModel,
    ApplicationStatusUpdateModel,
    PracticeTopicsResponseModel,
)
from models.user_model import User
from models.user_job_model import UserJob
from services.application_autopsy_service import CLOSED_OUTCOMES, run_application_autopsy
from services.application_service import ALLOWED_TRANSITIONS, build_new_application, change_status, record_event
from services.fit_report_service import compute_fit_report, find_fit_report, fit_report_response
from services.interview_stress_test_service import generate_resume_defense_matrix
from services.llm_client import LLMUnavailable, ai_unavailable_http
from services.pack_service import Outreach, build_pack, export_pack, freeze_pack, get_pack, pack_response, save_pack
from services.reminder_service import as_utc, utc_due_date, user_zone
from services.user_job_service import find_user_job, set_user_job_state
from utils.auth import get_current_user


router = APIRouter(prefix="/applications", tags=["Applications"])


@router.post("", response_model=ApplicationResponseModel)
def create_application(
    request: ApplicationCreateModel,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user_job = find_user_job(db, current_user.id, request.job_id)
    if not user_job:
        raise HTTPException(status_code=404, detail="Job not found.")
    job, _ = user_job

    if request.resume_id:
        resume = db.query(Resume).filter(
            Resume.id == request.resume_id,
            Resume.user_id == current_user.id,
        ).first()
        if not resume:
            raise HTTPException(status_code=404, detail="Resume not found.")

    if request.resume_version_id:
        version = _eligible_resume_version(db, current_user.id, request.job_id, request.resume_version_id, invalid_status=422)
        if request.resume_id and version.resume_id != request.resume_id:
            raise HTTPException(status_code=422, detail="The resume and version do not match.")
        resume_id = version.resume_id
    else:
        resume_id = request.resume_id

    existing = db.query(Application).filter(
        Application.user_id == current_user.id,
        Application.job_id == request.job_id,
    ).first()
    if existing:
        set_user_job_state(db, current_user.id, request.job_id, "saved")
        db.commit()
        return existing

    try:
        application_data = build_new_application(
            request.job_id,
            resume_id,
            request.confirmed,
            resume_version_id=request.resume_version_id,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    application_data.pop("timeline")
    application = Application(
        id=str(uuid4()),
        user_id=current_user.id,
        **application_data,
    )
    db.add(application)
    record_event(db, application, "status_changed", to_status="Saved", source="user")
    if application.resume_version_id:
        record_event(db, application, "resume_linked", resume_version_id=application.resume_version_id, source="user")
    set_user_job_state(db, current_user.id, request.job_id, "saved")
    db.commit()
    db.refresh(application)
    return application


@router.get("/all", response_model=list[ApplicationResponseModel])
def get_all_applications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Application).options(joinedload(Application.job)).filter(
        Application.user_id == current_user.id
    ).order_by(Application.created_at.desc()).all()


@router.get("/transitions")
def get_application_transitions(current_user: User = Depends(get_current_user)):
    statuses = list(ALLOWED_TRANSITIONS)
    return {
        "statuses": statuses,
        "transitions": {status: [target for target in statuses if target in targets]
                        for status, targets in ALLOWED_TRANSITIONS.items()},
    }


@router.get("/{application_id}", response_model=ApplicationResponseModel)
def get_application(
    application_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = _get_owned_application(db, application_id, current_user.id)
    return application


@router.patch("/{application_id}/status", response_model=ApplicationResponseModel)
def update_application_status(
    application_id: str,
    request: ApplicationStatusUpdateModel,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = _get_owned_application(db, application_id, current_user.id, lock=True)
    follow_up_at = utc_due_date(current_user, request.follow_up_at) if "follow_up_at" in request.model_fields_set else application.follow_up_at

    try:
        status_change = change_status(application.status, request.status, "user", follow_up_at=follow_up_at)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    previous_status = application.status
    application.status = status_change["status"]
    application.status_source = status_change["status_source"]
    event = status_change["timeline_event"]
    attribution = {"resume_version_id": application.resume_version_id,
                   "source_board": application.job.source if application.job else None} if application.status == "Applied" else {}
    record_event(db, application, event.get("event", "status_changed"), from_status=previous_status,
                 to_status=application.status, source="user", occurred_at=datetime.fromisoformat(event["created_at"]), **attribution)
    if application.status == "Applied" and freeze_pack(db, application):
        record_event(db, application, "pack_frozen", status=application.status, source="user")
    if "next_action" in request.model_fields_set:
        application.next_action = request.next_action
    if "notes" in request.model_fields_set:
        _update_event_field(db, application, "notes", request.notes)
    if "deadline" in request.model_fields_set:
        application.deadline = utc_due_date(current_user, request.deadline)
    if "follow_up_at" in status_change or "follow_up_at" in request.model_fields_set:
        _update_event_field(db, application, "follow_up_at", status_change.get("follow_up_at", follow_up_at))

    db.commit()
    db.refresh(application)
    return application


@router.patch("/{application_id}/resume", response_model=ApplicationResponseModel)
def link_resume_version(
    application_id: str,
    request: ApplicationResumeLinkModel,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = _get_owned_application(db, application_id, current_user.id, lock=True)
    version = _eligible_resume_version(db, current_user.id, application.job_id, request.resume_version_id)
    if application.resume_version_id == version.id:
        return application
    application.resume_id = version.resume_id
    application.resume_version_id = version.id
    record_event(db, application, "resume_linked", resume_version_id=version.id, status=application.status, source="user")
    db.commit()
    db.refresh(application)
    return application


@router.patch("/{application_id}", response_model=ApplicationResponseModel)
def update_application_details(
    application_id: str,
    request: ApplicationDetailsUpdateModel,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = _get_owned_application(db, application_id, current_user.id, lock=True)
    for field, value in request.model_dump(exclude_unset=True).items():
        if field in {"deadline", "follow_up_at", "interview_at"}:
            value = utc_due_date(current_user, value)
        _update_event_field(db, application, field, value)
    db.commit()
    db.refresh(application)
    return application


@router.delete("/{application_id}")
def delete_application(
    application_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = _get_owned_application(db, application_id, current_user.id)
    db.query(ApplicationPack).filter(ApplicationPack.application_id == application.id).delete()
    db.delete(application)
    db.commit()
    return {"message": "Application deleted successfully"}


class PackRequest(BaseModel):
    screening_questions: list[Annotated[str, Field(min_length=1, max_length=1000)]] = Field(default_factory=list, max_length=10)


class ManualAnswer(BaseModel):
    question: str = Field(max_length=1000)
    answer: str = Field(max_length=5000)


class ManualPack(BaseModel):
    cover_letter: str = Field(default="", max_length=30_000)
    screening: list[ManualAnswer] = Field(default_factory=list, max_length=10)
    outreach: Outreach = Field(default_factory=Outreach)


def _update_event_field(db, application, field, value):
    previous = getattr(application, field)
    if previous == value or isinstance(previous, datetime) and isinstance(value, datetime) and as_utc(previous) == as_utc(value):
        return
    setattr(application, field, value)
    if field == "notes":
        record_event(db, application, "note", note=value, source="user")
    if field == "follow_up_at":
        record_event(db, application, "follow_up_set", date=value.isoformat() if value else None, source="user")
    if field == "interview_at" and value is not None:
        record_event(db, application, "interview_round", scheduled_at=value.isoformat(), source="user")


class CompleteFollowUp(BaseModel):
    snooze_days: int = Field(7, ge=0, le=90)


@router.post("/{application_id}/follow-up/complete", response_model=ApplicationResponseModel)
def complete_follow_up(application_id: str, request: CompleteFollowUp, db=Depends(get_db), user=Depends(get_current_user)):
    application = _get_owned_application(db, application_id, user.id, lock=True)
    zone = user_zone(user)
    today = datetime.now(timezone.utc).astimezone(zone).date()
    record_event(db, application, "follow_up_done", status=application.status, source="user", local_date=today.isoformat())
    scheduled = datetime.combine(today + timedelta(days=request.snooze_days), time.min, zone) if request.snooze_days else None
    _update_event_field(db, application, "follow_up_at", as_utc(scheduled) if scheduled else None)
    db.commit()
    return application


@router.get("/{application_id}/events")
def read_events(application_id: str, db=Depends(get_db), user=Depends(get_current_user)):
    application = _get_owned_application(db, application_id, user.id)
    return {"items": [{
        "id": event.id, "kind": event.kind, "from_status": event.from_status, "to_status": event.to_status,
        "data": event.data, "occurred_at": event.occurred_at,
    } for event in application.events]}


def _require_pack(db, application):
    pack = get_pack(db, application)
    if not pack:
        raise HTTPException(status_code=404, detail="Application pack not found.")
    return pack


@router.get("/{application_id}/pack")
def read_pack(application_id: str, db=Depends(get_db), user=Depends(get_current_user)):
    return pack_response(_require_pack(db, _get_owned_application(db, application_id, user.id)))


@router.post("/{application_id}/pack")
def draft_pack(application_id: str, request: PackRequest, db=Depends(get_db), user=Depends(get_current_user)):
    application = _get_owned_application(db, application_id, user.id)
    questions = [question.strip() for question in request.screening_questions if question.strip()]
    try:
        pack = build_pack(db, user=user, application=application, screening_questions=questions)
    except LLMUnavailable as error:
        raise ai_unavailable_http(error) from error
    record_event(db, application, "pack_built", status=application.status, source="user")
    db.commit()
    return pack_response(pack)


@router.put("/{application_id}/pack")
def write_pack(application_id: str, request: ManualPack, db=Depends(get_db), user=Depends(get_current_user)):
    application = _get_owned_application(db, application_id, user.id, lock=True)
    pack = save_pack(db, application, request.cover_letter,
                     [item.model_dump() for item in request.screening], request.outreach.model_dump())
    record_event(db, application, "pack_built", status=application.status, source="user")
    db.commit()
    return pack_response(pack)


@router.get("/{application_id}/pack/export")
def download_pack(application_id: str, format: Literal["pdf", "zip"] = "zip", db=Depends(get_db), user=Depends(get_current_user)):
    pack = _require_pack(db, _get_owned_application(db, application_id, user.id))
    content, media_type, filename = export_pack(pack, format)
    return Response(content, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.post("/{application_id}/stress-test", response_model=PracticeTopicsResponseModel)
def stress_test_application(
    application_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = _get_owned_application(db, application_id, current_user.id)
    ctx = _resolve_application_context(db, application, current_user.id)
    result = generate_resume_defense_matrix(
        resume_text=ctx["resume_text"],
        job_description=ctx["job_description"],
        company=ctx["company"],
    )
    return {**result, "context": ctx["sources"]}


@router.post("/{application_id}/autopsy")
def autopsy_application(
    application_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    application = _get_owned_application(db, application_id, current_user.id)
    if application.status.lower() not in CLOSED_OUTCOMES:
        raise HTTPException(status_code=404, detail="An outcome review is available after the application closes.")
    ctx = _resolve_application_context(db, application, current_user.id)
    resume, version, job = ctx["resume"], ctx["version"], ctx["job"]
    report = None
    if job is not None and ctx["resume_text"]:
        resume_ref = version.id if version is not None else f"resume:{resume.id}"
        match = find_fit_report(db, user_id=current_user.id, job_id=job.id, resume_ref=resume_ref)
        if match is None:
            match = compute_fit_report(db, user=current_user, job=job, resume=resume, resume_version=version)
            db.commit()
        report = fit_report_response(match)
    result = run_application_autopsy(
        resume_text=ctx["resume_text"],
        job_description=ctx["job_description"],
        application_notes=application.notes or "",
        status=application.status or "rejected",
        fit_report=report,
    )
    return {**result, "context": ctx["sources"], "fit_report": report}


def _resolve_application_context(db: Session, application: Application, user_id: int):
    resume_text = ""
    resume_source = None
    resume = None
    version = None
    if application.resume_version_id:
        version = db.query(ResumeVersion).filter(
            ResumeVersion.id == application.resume_version_id,
            ResumeVersion.user_id == user_id,
        ).first()
        if version:
            resume_text = (version.content or version.base_content or "").strip()
            if resume_text:
                resume_source = "application_version"

    if not resume_text and application.resume_id:
        resume = db.query(Resume).filter(
            Resume.id == application.resume_id,
            Resume.user_id == user_id,
        ).first()
        if resume and resume.raw_text:
            resume_text = resume.raw_text.strip()
            if resume_text:
                resume_source = "application_resume"

    if not resume_text:
        resume = db.query(Resume).filter(
            Resume.user_id == user_id,
        ).order_by(Resume.created_at.desc()).first()
        if resume and resume.raw_text:
            resume_text = resume.raw_text.strip()
            if resume_text:
                resume_source = "latest_resume"

    company = ""
    job = None
    job_description = (version.job_description or "").strip() if version else ""
    job_description_source = "application_version" if job_description else None
    if application.job_id:
        job = db.query(Job).filter(Job.id == application.job_id).first()
        if job:
            company = job.company or ""
            if not job_description and job.description:
                job_description = job.description.strip()
                if job_description:
                    job_description_source = "job_posting"

    return {
        "resume_text": resume_text,
        "job_description": job_description,
        "company": company,
        "job": job,
        "resume": resume,
        "version": version if resume_source == "application_version" else None,
        "sources": {"resume_source": resume_source, "job_description_source": job_description_source},
    }


def _get_owned_application(db, application_id, user_id, *, lock=False):
    query = db.query(Application).options(joinedload(Application.job)).filter(
        Application.id == application_id,
        Application.user_id == user_id,
    )
    if lock:
        query = query.with_for_update(of=Application).populate_existing()
    application = query.first()

    if not application:
        raise HTTPException(status_code=404, detail="Application not found.")
    return application


def _eligible_resume_version(db, user_id, job_id, version_id, *, invalid_status=400):
    version = db.query(ResumeVersion).filter(ResumeVersion.id == version_id, ResumeVersion.user_id == user_id).first()
    if version is None:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    if version.approval_status != "approved":
        raise HTTPException(status_code=invalid_status, detail="Approve this resume version before linking it.")
    if version.job_id and version.job_id != job_id:
        raise HTTPException(status_code=invalid_status, detail="This resume version belongs to a different job.")
    return version
