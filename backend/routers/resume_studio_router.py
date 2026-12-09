from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from agents.career_supervisor import run_career_workflow
from models.database import get_db
from models.job_model import Job
from models.resume_model import Resume
from models.resume_version_model import ResumeVersion
from models.user_model import User
from services.ats_pdf_service import generate_ats_pdf
from services.ats_scorer_service import calculate_ats_score
from services.cover_letter_service import generate_tailored_cover_letter
from services.docx_resume_service import create_tailored_docx
from services.matching_service import match_resume_to_job
from services.recruiter_xray_service import analyze_recruiter_xray
from services.llm_client import LLMUnavailable, ai_unavailable_http
from services.resume_tailoring_service import edit_resume_text
from services.tailor_service import tailor_for_job
from services.resume_diff_service import apply_change_decisions, build_line_changes
from services.user_job_service import find_user_job
from utils.auth import get_current_user


router = APIRouter(prefix="/resume-studio", tags=["Resume Studio"])


class EvidenceReviewRequest(BaseModel):
    resume_text: str = Field(max_length=50_000)
    job_description: str | None = Field(default=None, max_length=50_000)


class ApplicationPackRequest(BaseModel):
    candidate_name: str = Field(default="Candidate", max_length=200)
    resume_text: str = Field(default="", max_length=50_000)
    job_title: str = Field(default="Software Engineer", max_length=300)
    company: str = Field(default="Company", max_length=300)
    job_description: str = Field(default="", max_length=50_000)


class ResumeAnalysisRequest(BaseModel):
    resume_id: str = Field(max_length=64)
    job_description: str | None = Field(default=None, max_length=50_000)
    job_id: str | None = Field(default=None, max_length=64)


class ResumeTailorRequest(BaseModel):
    resume_id: str = Field(max_length=64)
    job_id: str = Field(max_length=64)
    instruction: str | None = Field(default=None, max_length=2_000)


class ResumePromptRequest(BaseModel):
    instruction: str = Field(min_length=1, max_length=2_000)


class ResumeManualDraftRequest(BaseModel):
    content: str = Field(min_length=1, max_length=50_000)


class ResumeChangeDecision(BaseModel):
    change_id: str
    status: Literal["accepted", "rejected"]


class ResumeReviewRequest(BaseModel):
    decisions: list[ResumeChangeDecision]


@router.post("/evidence-review")
def review_resume_evidence(
    payload: EvidenceReviewRequest,
    current_user: User = Depends(get_current_user),
):
    return analyze_recruiter_xray(payload.resume_text, payload.job_description or "")


@router.post("/application-pack")
def get_application_pack(
    payload: ApplicationPackRequest,
    current_user: User = Depends(get_current_user),
):
    return generate_tailored_cover_letter(
        candidate_name=payload.candidate_name,
        resume_text=payload.resume_text,
        job_title=payload.job_title,
        company=payload.company,
        job_description=payload.job_description,
    )


@router.post("/analyze")
def analyze_resume(
    request: ResumeAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    resume = _get_owned_resume(db, request.resume_id, current_user.id)
    job_description = (request.job_description or "").strip()

    if request.job_id:
        user_job = find_user_job(db, current_user.id, request.job_id)
        if not user_job:
            raise HTTPException(status_code=404, detail="Job not found in your workspace.")
        job, _ = user_job
        if not job_description:
            job_description = job.description or ""

    if not job_description:
        raise HTTPException(status_code=400, detail="Add a job description to continue.")

    workflow_result = run_career_workflow({
        "task": "analyze_resume",
        "resume_text": resume.raw_text,
        "job_description": job_description,
    })
    analysis = workflow_result["resume_analysis"]
    version = ResumeVersion(
        id=str(uuid4()),
        user_id=current_user.id,
        resume_id=resume.id,
        job_id=request.job_id,
        job_description=job_description,
        base_content=resume.raw_text,
        content=resume.raw_text,
        changes=[],
        approval_status="draft",
        provenance="rule:analysis",
        requirements=analysis["requirements"],
        matched_skills=analysis["matched_skills"],
        missing_skills=analysis["missing_skills"],
        evidence_map=analysis["evidence_map"],
        project_suggestions=analysis["project_suggestions"],
        prompt_history=[],
        template_mode="same_docx_template" if resume.file_type == "docx" else "clean_pdf",
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return {**_version_response(version), "content_changes": []}


@router.post("/tailor")
def tailor_resume(
    request: ResumeTailorRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    resume = _get_owned_resume(db, request.resume_id, current_user.id)
    user_job = find_user_job(db, current_user.id, request.job_id)
    if not user_job:
        raise HTTPException(status_code=404, detail="Job not found in your workspace.")
    job, _ = user_job
    if not (job.description or "").strip():
        raise HTTPException(status_code=400, detail="This job has no description to tailor against.")
    try:
        version = tailor_for_job(db, user=current_user, resume=resume, job=job,
                                 instruction=request.instruction)
    except LLMUnavailable as error:
        raise ai_unavailable_http(error) from error
    return _version_response(version)


@router.get("/versions")
def list_versions(
    resume_id: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(ResumeVersion).filter(ResumeVersion.user_id == current_user.id)
    if resume_id:
        query = query.filter(ResumeVersion.resume_id == resume_id)
    versions = query.order_by(ResumeVersion.created_at.desc()).all()
    return [_version_response(version) for version in versions]


@router.post("/versions/{version_id}/prompt")
def prompt_resume_version(
    version_id: str,
    request: ResumePromptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    version = _get_owned_version(db, version_id, current_user.id)
    resume = _get_owned_resume(db, version.resume_id, current_user.id)

    base_content = version.base_content if version.approval_status == "draft" else version.content
    try:
        edit = edit_resume_text(
            resume.raw_text,
            version.content,
            request.instruction,
            version.job_description,
            db=db,
            user_id=current_user.id,
        )
    except LLMUnavailable as error:
        raise ai_unavailable_http(error) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    updated_content = edit.content

    new_version = ResumeVersion(
        id=str(uuid4()),
        user_id=current_user.id,
        resume_id=version.resume_id,
        job_id=version.job_id,
        job_description=version.job_description,
        base_content=base_content,
        content=updated_content,
        changes=build_line_changes(base_content, updated_content),
        approval_status="draft",
        provenance=edit.provenance,
        source_version_id=version.id,
        requirements=version.requirements,
        matched_skills=version.matched_skills,
        missing_skills=version.missing_skills,
        evidence_map=version.evidence_map,
        project_suggestions=version.project_suggestions,
        prompt_history=[
            *(version.prompt_history or []),
            {"instruction": request.instruction, "source_version_id": version.id},
        ],
        template_mode=version.template_mode,
    )
    db.add(new_version)
    db.commit()
    db.refresh(new_version)
    return _version_response(new_version)


@router.post("/versions/{version_id}/draft")
def save_manual_resume_draft(
    version_id: str,
    request: ResumeManualDraftRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    version = _get_owned_version(db, version_id, current_user.id)
    content = "\n".join(line.rstrip() for line in request.content.splitlines())
    if not content.strip():
        raise HTTPException(status_code=400, detail="Enter some resume text before saving.")
    if content == version.content:
        return _version_response(version)

    base_content = version.base_content if version.approval_status == "draft" else version.content
    match = match_resume_to_job(content, version.job_description)
    new_version = ResumeVersion(
        id=str(uuid4()),
        user_id=current_user.id,
        resume_id=version.resume_id,
        job_id=version.job_id,
        job_description=version.job_description,
        base_content=base_content,
        content=content,
        changes=build_line_changes(base_content, content),
        approval_status="draft",
        source_version_id=version.id,
        requirements=match["requirements"],
        matched_skills=match["matched_skills"],
        missing_skills=match["missing_skills"],
        evidence_map=match["evidence_map"],
        project_suggestions=version.project_suggestions,
        prompt_history=version.prompt_history,
        template_mode=version.template_mode,
    )
    db.add(new_version)
    db.commit()
    db.refresh(new_version)
    return _version_response(new_version)


@router.post("/versions/{version_id}/review")
def review_resume_version(
    version_id: str,
    request: ResumeReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    version = _get_owned_version(db, version_id, current_user.id)
    if version.approval_status != "draft":
        raise HTTPException(status_code=409, detail="Only a draft can be reviewed.")

    decisions = {decision.change_id: decision.status for decision in request.decisions}
    known_change_ids = {change["id"] for change in (version.changes or [])}
    if set(decisions) - known_change_ids:
        raise HTTPException(status_code=400, detail="The review contains an unknown change.")
    blocked = {change["id"] for change in (version.changes or []) if change.get("status") == "blocked"}
    if any(decisions.get(change_id) == "accepted" for change_id in blocked):
        raise HTTPException(
            status_code=400,
            detail="A flagged change uses facts your resume doesn't contain. Reject it or edit the draft.",
        )

    try:
        reviewed = apply_change_decisions(
            version.base_content,
            version.changes or [],
            decisions,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    match = match_resume_to_job(reviewed["content"], version.job_description)
    approved_version = ResumeVersion(
        id=str(uuid4()),
        user_id=current_user.id,
        resume_id=version.resume_id,
        job_id=version.job_id,
        job_description=version.job_description,
        base_content=version.base_content,
        content=reviewed["content"],
        changes=reviewed["changes"],
        approval_status="approved",
        provenance=version.provenance or "manual",
        source_version_id=version.id,
        approved_at=datetime.now(timezone.utc),
        requirements=match["requirements"],
        matched_skills=match["matched_skills"],
        missing_skills=match["missing_skills"],
        evidence_map=match["evidence_map"],
        project_suggestions=version.project_suggestions,
        prompt_history=version.prompt_history,
        template_mode=version.template_mode,
    )
    db.add(approved_version)
    db.commit()
    db.refresh(approved_version)
    return _version_response(approved_version)


@router.get("/versions/{version_id}/download")
def download_resume_version(
    version_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    version = _get_owned_version(db, version_id, current_user.id)
    resume = _get_owned_resume(db, version.resume_id, current_user.id)

    if version.approval_status != "approved":
        raise HTTPException(status_code=409, detail="Review every proposed change before downloading.")

    if resume.file_type == "docx":
        stored_filename = resume.stored_filename or f"{resume.id}.docx"
        original_path = Path(__file__).resolve().parents[1] / "data" / "resumes" / Path(stored_filename).name
        if not original_path.exists():
            raise HTTPException(status_code=404, detail="The original DOCX template is missing.")
        try:
            document = create_tailored_docx(
                str(original_path),
                resume.raw_text,
                version.content,
            )
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        return StreamingResponse(
            document,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": "attachment; filename=careerpilot-tailored-resume.docx"},
        )

    document = generate_ats_pdf(version.content)
    return StreamingResponse(
        document,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=careerpilot-tailored-resume.pdf"},
    )


def _get_owned_resume(db, resume_id, user_id):
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == user_id,
    ).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return resume


def _get_owned_version(db, version_id, user_id):
    version = db.query(ResumeVersion).filter(
        ResumeVersion.id == version_id,
        ResumeVersion.user_id == user_id,
    ).first()
    if not version:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    return version


def _version_response(version):
    ats_diag = calculate_ats_score(
        version.content or version.base_content or "",
        version.job_description or "",
    )
    return {
        "id": version.id,
        "resume_id": version.resume_id,
        "job_id": version.job_id,
        "job_description": version.job_description,
        "base_content": version.base_content,
        "content": version.content,
        "changes": version.changes or [],
        "approval_status": version.approval_status,
        "source_version_id": version.source_version_id,
        "approved_at": version.approved_at,
        "requirements": version.requirements or [],
        "matched_skills": version.matched_skills or [],
        "missing_skills": version.missing_skills or [],
        "evidence_map": version.evidence_map or {},
        "project_suggestions": version.project_suggestions or [],
        "prompt_history": version.prompt_history or [],
        "template_mode": version.template_mode,
        "provenance": version.provenance or "manual",
        "ats_score": ats_diag["overall_score"],
        "ats_diagnostic": ats_diag,
        "created_at": version.created_at,
    }


