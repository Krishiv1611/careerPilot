from datetime import datetime, timezone
from secrets import token_urlsafe
from urllib.parse import urlencode
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agents.career_supervisor import run_career_workflow
from models.database import get_db
from models.github_connection_model import GitHubConnection
from models.github_evidence_model import GitHubEvidence
from models.resume_version_model import ResumeVersion
from models.user_model import User
from services.github_mcp_service import (
    INSTALL_STATE_TTL,
    GitHubAuthorizationError,
    authorize_installation,
    build_installation_url,
    check_installation_state,
    create_installation_token,
    fetch_repository_evidence,
    github_mcp_configured,
    list_installation_repositories,
    uninstall_installation,
)
from services.github_evidence_service import build_github_resume_proposal
from services.resume_diff_service import build_line_changes
from utils.auth import COOKIE_NAME, get_current_user, user_from_session


from config import get_settings
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/github", tags=["GitHub evidence"])
GITHUB_STATE_COOKIE = "careerpilot_github_state"


class GitHubEvidenceRequest(BaseModel):
    resume_version_id: str
    repositories: list[str]


class GitHubEvidenceApprovalRequest(BaseModel):
    selected_skills: list[str]
    contribution: str
    wording: str
    outcome: str | None = None
    confirmed: bool = False


@router.get("/status")
def github_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    connection = db.query(GitHubConnection).filter(
        GitHubConnection.user_id == current_user.id,
        GitHubConnection.oauth_verified_at.is_not(None),
    ).first()
    return {
        "configured": github_mcp_configured(),
        "connected": connection is not None,
        "account_login": connection.account_login if connection else None,
        "provider": "GitHub App",
    }


@router.post("/connect")
def connect_github(request: Request, response: Response, db: Session = Depends(get_db),
                   current_user: User = Depends(get_current_user)):
    session_token = request.cookies.get(COOKIE_NAME)
    session_user, _ = user_from_session(db, session_token)
    if session_user is None or session_user.id != current_user.id:
        raise HTTPException(status_code=401, detail="Sign in from this browser before connecting GitHub.")
    nonce = token_urlsafe(32)
    try:
        url = build_installation_url(current_user.id, session_token, nonce)
    except ValueError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    response.set_cookie(GITHUB_STATE_COOKIE, nonce, max_age=int(INSTALL_STATE_TTL.total_seconds()),
                        httponly=True, samesite="lax", secure=get_settings().cookie_secure, path="/")
    return {"authorization_url": url}


@router.get("/callback")
def github_callback(
    request: Request,
    installation_id: str | None = None,
    state: str | None = None,
    code: str | None = None,
    db: Session = Depends(get_db),
):
    session_token = request.cookies.get(COOKIE_NAME)
    nonce = request.cookies.get(GITHUB_STATE_COOKIE)
    user, _ = user_from_session(db, session_token)
    if user is None or not nonce or not state:
        return _github_redirect("invalid_state")
    try:
        check_installation_state(state, user.id, session_token, nonce)
        if not code:
            return _github_redirect("authorization_required")
        if installation_id and (not installation_id.isascii() or not installation_id.isdecimal() or len(installation_id) > 20):
            return _github_redirect("installation_not_authorized")
        verified_id, account_login = authorize_installation(code, int(installation_id) if installation_id else None)
    except GitHubAuthorizationError as error:
        return _github_redirect(error.reason)

    installation_id = str(verified_id)
    previous_owner = db.query(GitHubConnection).filter(
        GitHubConnection.installation_id == installation_id,
        GitHubConnection.user_id != user.id,
    ).with_for_update().first()
    if previous_owner and previous_owner.oauth_verified_at is not None:
        return _github_redirect("already_linked")

    connection = db.query(GitHubConnection).filter(
        GitHubConnection.user_id == user.id,
    ).with_for_update().first()
    try:
        if previous_owner:
            db.delete(previous_owner)
            db.flush()
        if not connection:
            connection = GitHubConnection(id=str(uuid4()), user_id=user.id)
            db.add(connection)
        connection.installation_id = installation_id
        connection.account_login = account_login
        connection.oauth_verified_at = datetime.now(timezone.utc)
        db.commit()
    except IntegrityError:
        db.rollback()
        return _github_redirect("already_linked")
    return _github_redirect()


def _github_redirect(reason: str | None = None) -> RedirectResponse:
    frontend_url = get_settings().frontend_url.rstrip("/")
    path = "/settings?" + urlencode({"github": "error", "reason": reason}) if reason else "/profile/tailor?github=connected"
    response = RedirectResponse(f"{frontend_url}{path}", status_code=303, headers={"Cache-Control": "no-store"})
    response.delete_cookie(GITHUB_STATE_COOKIE, path="/")
    return response


@router.get("/repositories")
def get_github_repositories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    connection = _get_connection(db, current_user.id)
    try:
        token = create_installation_token(connection.installation_id)
        return list_installation_repositories(token)
    except Exception as error:
        raise HTTPException(status_code=502, detail="GitHub repositories could not be loaded.") from error


@router.post("/evidence")
async def find_github_evidence(
    request: GitHubEvidenceRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    version = db.query(ResumeVersion).filter(
        ResumeVersion.id == request.resume_version_id,
        ResumeVersion.user_id == current_user.id,
    ).first()
    if not version:
        raise HTTPException(status_code=404, detail="Resume version not found.")
    if not request.repositories or len(request.repositories) > 5:
        raise HTTPException(status_code=400, detail="Choose between one and five repositories.")

    connection = _get_connection(db, current_user.id)
    try:
        token = create_installation_token(connection.installation_id)
        allowed_repositories = list_installation_repositories(token)
        allowed_by_name = {repo["full_name"]: repo for repo in allowed_repositories}

        repository_evidence = []
        evidence_records = {}
        for full_name in request.repositories:
            if full_name not in allowed_by_name:
                raise HTTPException(status_code=403, detail=f"Repository is not approved: {full_name}")
            evidence = await fetch_repository_evidence(token, allowed_by_name[full_name])
            evidence_id = str(uuid4())
            evidence["evidence_id"] = evidence_id
            repository_evidence.append(evidence)

            evidence_record = GitHubEvidence(
                id=evidence_id,
                user_id=current_user.id,
                resume_version_id=version.id,
                repository=full_name,
                evidence=evidence,
                approval_status="pending",
                approved_skills=[],
            )
            db.add(evidence_record)
            evidence_records[evidence_id] = evidence_record

        workflow_result = await run_in_threadpool(run_career_workflow, {
            "task": "rank_github_evidence",
            "missing_skills": version.missing_skills or [],
            "repository_evidence": repository_evidence,
        })
        result = workflow_result["github_project_result"]
        for project in result["projects"]:
            evidence_record = evidence_records.get(project.get("evidence_id"))
            if evidence_record:
                evidence_record.evidence = {
                    **evidence_record.evidence,
                    "matching_skills": project["matching_skills"],
                }
                project["approval_status"] = evidence_record.approval_status
        db.commit()
        return result
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=502, detail="GitHub MCP evidence retrieval failed.") from error


@router.post("/evidence/{evidence_id}/approve")
def approve_github_evidence(
    evidence_id: str,
    request: GitHubEvidenceApprovalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    evidence_record = db.query(GitHubEvidence).filter(
        GitHubEvidence.id == evidence_id,
        GitHubEvidence.user_id == current_user.id,
    ).first()
    if not evidence_record:
        raise HTTPException(status_code=404, detail="GitHub evidence not found.")
    if evidence_record.approval_status != "pending":
        raise HTTPException(status_code=409, detail="This GitHub evidence was already reviewed.")

    source_version = db.query(ResumeVersion).filter(
        ResumeVersion.id == evidence_record.resume_version_id,
        ResumeVersion.user_id == current_user.id,
    ).first()
    if not source_version:
        raise HTTPException(status_code=404, detail="Resume version not found.")

    try:
        proposal = build_github_resume_proposal(
            repository=evidence_record.repository,
            evidence=evidence_record.evidence,
            selected_skills=request.selected_skills,
            contribution=request.contribution,
            wording=request.wording,
            outcome=request.outcome or "",
            confirmed=request.confirmed,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    proposed_content = source_version.content.rstrip() + "\n" + proposal["resume_line"]
    proposal_version = ResumeVersion(
        id=str(uuid4()),
        user_id=current_user.id,
        resume_id=source_version.resume_id,
        job_id=source_version.job_id,
        job_description=source_version.job_description,
        base_content=source_version.content,
        content=proposed_content,
        changes=build_line_changes(source_version.content, proposed_content),
        approval_status="draft",
        source_version_id=source_version.id,
        requirements=source_version.requirements,
        matched_skills=sorted(set(source_version.matched_skills or []) | set(proposal["skills"])),
        missing_skills=[
            skill for skill in (source_version.missing_skills or [])
            if skill.casefold() not in {item.casefold() for item in proposal["skills"]}
        ],
        evidence_map={
            **(source_version.evidence_map or {}),
            **{skill: f"GitHub: {evidence_record.repository}" for skill in proposal["skills"]},
        },
        project_suggestions=source_version.project_suggestions,
        prompt_history=[
            *(source_version.prompt_history or []),
            {"source": "github_evidence", "evidence_id": evidence_record.id},
        ],
        template_mode=source_version.template_mode,
    )
    db.add(proposal_version)

    evidence_record.approval_status = "approved"
    evidence_record.student_contribution = proposal["contribution"]
    evidence_record.approved_wording = proposal["wording"]
    evidence_record.approved_skills = proposal["skills"]
    evidence_record.outcome = proposal["outcome"]
    evidence_record.proposal_version_id = proposal_version.id
    evidence_record.approved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(proposal_version)

    return {
        "evidence_id": evidence_record.id,
        "approval_status": evidence_record.approval_status,
        "version": _version_response(proposal_version),
    }


@router.delete("/connection")
def disconnect_github(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    connection = db.query(GitHubConnection).filter(
        GitHubConnection.user_id == current_user.id
    ).with_for_update().first()
    installation_id = int(connection.installation_id) if connection and connection.oauth_verified_at is not None else None
    db.query(GitHubEvidence).filter(GitHubEvidence.user_id == current_user.id).delete()
    if connection:
        db.delete(connection)
    db.commit()
    return {"uninstalled": uninstall_installation(installation_id) if installation_id is not None else False}


def _get_connection(db, user_id):
    connection = db.query(GitHubConnection).filter(
        GitHubConnection.user_id == user_id,
        GitHubConnection.oauth_verified_at.is_not(None),
    ).first()
    if not connection:
        raise HTTPException(status_code=404, detail="Connect GitHub first.")
    return connection


def _version_response(version):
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
        "created_at": version.created_at,
    }
