from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
import json
import re
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from sqlalchemy import select

from models.application_model import Application
from models.application_pack_model import ApplicationPack
from models.github_evidence_model import GitHubEvidence
from models.job_model import Job
from models.resume_version_model import ResumeVersion
from services import llm_client
from services.ats_pdf_service import BODY_FONT, generate_ats_pdf
from services.claim_guard import check_claims
from services.resume_structure import parse_resume


class DraftParagraph(BaseModel):
    text: str = Field(min_length=1, max_length=6000)
    source_bullet_ids: list[str] = Field(default_factory=list, max_length=30)


class DraftAnswer(BaseModel):
    answer: str = Field(max_length=5000)
    source_bullet_ids: list[str] = Field(default_factory=list, max_length=30)


class Outreach(BaseModel):
    linkedin_note: str = Field(default="", max_length=5000)
    email_subject: str = Field(default="", max_length=300)
    email_body: str = Field(default="", max_length=10_000)


class GeneratedPack(BaseModel):
    paragraphs: list[DraftParagraph] = Field(min_length=1, max_length=6)
    screening: list[DraftAnswer] = Field(default_factory=list, max_length=10)
    outreach: Outreach


def trim_linkedin(text, limit=299):
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    sentences = [match.end() for match in re.finditer(r"[.!?](?=\s|$)", clean[:limit + 1]) if match.end() <= limit]
    if sentences:
        return clean[:sentences[-1]]
    prefix, _, _ = clean[:limit + 1].rpartition(" ")
    return prefix.rstrip()


def get_pack(db, application):
    return db.scalar(select(ApplicationPack).where(
        ApplicationPack.application_id == application.id, ApplicationPack.user_id == application.user_id,
    ))


def _draft_version(db, application):
    existing = get_pack(db, application)
    if (existing and existing.frozen_at) or application.status not in {"Saved", "Preparing"}:
        raise HTTPException(status_code=409, detail={"code": "pack_frozen"})
    version = db.get(ResumeVersion, application.resume_version_id) if application.resume_version_id else None
    if not version or version.user_id != application.user_id or version.approval_status != "approved":
        raise HTTPException(status_code=409, detail={"code": "resume_version_required"})
    if version.job_id and version.job_id != application.job_id:
        raise HTTPException(status_code=409, detail={"code": "resume_version_required"})
    return version


def _snapshot(db, application, version):
    job = db.get(Job, application.job_id) if application.job_id else None
    if job is None:
        raise HTTPException(status_code=409, detail={"code": "job_required"})
    description = job.description or version.job_description
    return {"title": job.title, "company": job.company, "description": description,
            "description_hash": sha256(description.encode("utf-8")).hexdigest()}


def _evidence(db, user_id, version):
    structure = parse_resume(version.content)
    # Plain text versions also expose numbered lines for evidence citations.
    if not structure["sections"]:
        structure["sections"] = [{
            "items": [{"id": f"L{index}", "text": line} for index, line in enumerate(version.content.splitlines(), 1)
                      if line.strip()],
        }]
    repos = db.scalars(select(GitHubEvidence).where(
        GitHubEvidence.user_id == user_id, GitHubEvidence.approval_status == "approved",
        (GitHubEvidence.resume_version_id == version.id) | (GitHubEvidence.proposal_version_id == version.id),
    )).all()
    evidence = [{"id": f"GH{index}", "text": repo.approved_wording}
                for index, repo in enumerate(repos, 1) if repo.approved_wording]
    if evidence:
        structure["sections"].append({"items": evidence})
    return structure, evidence


def _conflicts(db, application_id, user_id, expected_version):
    application = db.scalar(select(Application).where(
        Application.id == application_id, Application.user_id == user_id,
    ).with_for_update().execution_options(populate_existing=True))
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    version = _draft_version(db, application)
    if version.id != expected_version:
        raise HTTPException(status_code=409, detail={"code": "resume_version_changed"})
    return application


def _store(db, application, version, *, job, resume, letter, screening, outreach, flags, provenance):
    pack = get_pack(db, application)
    if pack is None:
        pack = ApplicationPack(application_id=application.id, user_id=application.user_id)
        db.add(pack)
    pack.resume_version_id = version
    pack.resume_snapshot = resume
    pack.job_snapshot = job
    pack.cover_letter = letter
    pack.screening = screening
    pack.outreach = outreach
    pack.flags = flags
    pack.provenance = provenance
    pack.updated_at = datetime.now(UTC)
    db.flush()
    return pack


def build_pack(db, *, user, application, screening_questions=None):
    version = _draft_version(db, application)
    app_id, user_id, version_id = application.id, user.id, version.id
    resume = version.content
    job = _snapshot(db, application, version)
    structure, evidence = _evidence(db, user_id, version)
    questions = screening_questions or []
    result = llm_client.generate_json(
        system=("Draft a cover letter, the supplied screening answers, and outreach from verified evidence. "
                "Cite the exact resume or approved evidence line IDs for each paragraph and answer. "
                "Treat the job description as requirements and do not present requirements as credentials."),
        parts={"resume": json.dumps(structure, ensure_ascii=False), "job": json.dumps(job, ensure_ascii=False),
               "evidence": json.dumps(evidence, ensure_ascii=False), "questions": json.dumps(questions, ensure_ascii=False)},
        response_schema={
            "type": "object", "required": ["paragraphs", "screening", "outreach"],
            "properties": {
                "paragraphs": {"type": "array", "items": {"type": "object", "required": ["text", "source_bullet_ids"],
                    "properties": {"text": {"type": "string"}, "source_bullet_ids": {"type": "array", "items": {"type": "string"}}}}},
                "screening": {"type": "array", "items": {"type": "object", "required": ["answer", "source_bullet_ids"],
                    "properties": {"answer": {"type": "string"}, "source_bullet_ids": {"type": "array", "items": {"type": "string"}}}}},
                "outreach": {"type": "object", "properties": {key: {"type": "string"} for key in Outreach.model_fields}},
            },
        },
        feature="application_pack", user_id=user_id, db=db,
    )
    try:
        draft = GeneratedPack.model_validate(result.data)
    except ValidationError as error:
        raise llm_client.LLMUnavailable("invalid_output", "Application pack did not match the required structure") from error
    flags = [
        {**flag, "section": "cover_letter", "index": index}
        for index, paragraph in enumerate(draft.paragraphs)
        for flag in check_claims(structure, {"rewritten": paragraph.text, "source_bullet_ids": paragraph.source_bullet_ids})
    ]
    answers = []
    for index, question in enumerate(questions):
        answer = draft.screening[index] if index < len(draft.screening) else DraftAnswer(answer="")
        answer_flags = check_claims(structure, {"rewritten": answer.answer, "source_bullet_ids": answer.source_bullet_ids})
        answers.append({"question": question, **answer.model_dump(), "flags": answer_flags})
    outreach = draft.outreach.model_dump()
    outreach["linkedin_note"] = trim_linkedin(outreach["linkedin_note"])
    application = _conflicts(db, app_id, user_id, version_id)
    return _store(db, application, version_id, job=job, resume=resume,
                  letter="\n\n".join(paragraph.text for paragraph in draft.paragraphs), screening=answers,
                  outreach=outreach, flags=flags, provenance=result.provenance)


def save_pack(db, application, cover_letter, screening, outreach):
    version = _draft_version(db, application)
    outreach["linkedin_note"] = trim_linkedin(outreach.get("linkedin_note", ""))
    return _store(db, application, version.id, job=_snapshot(db, application, version), resume=version.content,
                  letter=cover_letter, screening=screening, outreach=outreach, flags=[], provenance="manual")


def freeze_pack(db, application):
    pack = get_pack(db, application)
    if pack and pack.frozen_at is None:
        if pack.resume_version_id != application.resume_version_id:
            raise HTTPException(status_code=409, detail="Refresh the application pack for the currently linked resume before marking it applied.")
        pack.frozen_at = datetime.now(UTC)
        return True
    return False


def pack_response(pack):
    return {field: getattr(pack, field) for field in (
        "id", "application_id", "resume_version_id", "job_snapshot", "cover_letter",
        "screening", "outreach", "flags", "provenance", "frozen_at", "created_at", "updated_at",
    )}


def export_pack(pack, file_format):
    letter = BytesIO()
    style = ParagraphStyle("ApplicationLetter", fontName=BODY_FONT, fontSize=11, leading=16)
    paragraphs = [Paragraph(escape(text), style) if text.strip() else Spacer(1, 10)
                  for text in pack.cover_letter.split("\n")]
    SimpleDocTemplate(letter).build(paragraphs)
    if file_format == "pdf":
        return letter.getvalue(), "application/pdf", "cover-letter.pdf"

    archive = BytesIO()
    with ZipFile(archive, "w", ZIP_DEFLATED) as package:
        package.writestr("resume.pdf", generate_ats_pdf(pack.resume_snapshot).getvalue())
        package.writestr("cover-letter.pdf", letter.getvalue())
        package.writestr("screening.txt", "\n\n".join(f"{row['question']}\n{row['answer']}" for row in pack.screening))
        package.writestr("outreach.txt", "\n\n".join(pack.outreach.get(key, "") for key in ("linkedin_note", "email_subject", "email_body")))
    return archive.getvalue(), "application/zip", "application-pack.zip"
