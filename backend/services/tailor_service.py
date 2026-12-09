"""Evidence-cited, per-bullet resume tailoring for one job.

One structured LLM call proposes rewrites for existing resume lines. Each
proposal must cite the lines it is based on; the claim guard checks it, and
anything flagged is returned as `blocked` with its flags and the questions the
model needs answered instead of inventing facts. Only clean proposals are
applied to the draft content; the user still reviews every change.
"""
from uuid import uuid4

from sqlalchemy.orm import Session

from services.claim_guard import check_claims
from services.llm_client import generate_json
from services.resume_structure import bullet_prefix, find_item, parse_resume


TAILOR_SYSTEM_PROMPT = (
    "You tailor a student's resume to one job. Propose rewrites only for lines that "
    "already exist; each line is shown with its id in square brackets. "
    "Each proposal must list in source_bullet_ids the ids of the lines whose facts it uses. "
    "Never invent metrics, percentages, employers, products, titles, or tools. If a stronger "
    "line would need a fact the resume does not contain, keep the line truthful and add a "
    "question to new_facts_needed instead. Use the job's language where the resume supports it. "
    "Do not rewrite the name, contact details, or section headings. Propose at most 12 changes."
)

TAILOR_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "proposals": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "bullet_id": {"type": "STRING"},
                    "rewritten": {"type": "STRING"},
                    "jd_requirements": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "source_bullet_ids": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "new_facts_needed": {"type": "ARRAY", "items": {"type": "STRING"}},
                },
                "required": ["bullet_id", "rewritten", "source_bullet_ids"],
            },
        },
    },
    "required": ["proposals"],
}

MAX_PROPOSALS = 12


def _annotated_resume(structure: dict) -> str:
    lines = list(structure["header"])
    for section in structure["sections"]:
        lines.append(section["heading"])
        lines.extend(f"[{item['id']}] {item['text']}" for item in section["items"])
    return "\n".join(lines)


def build_tailored_changes(structure: dict, base_text: str, proposals: list[dict]) -> tuple[str, list[dict]]:
    """Turn LLM proposals into review changes; return (draft content, changes)."""
    base_lines = [line.rstrip() for line in base_text.splitlines()]
    draft_lines = list(base_lines)
    changes = []
    seen = set()
    ordered = sorted(
        (p for p in proposals if find_item(structure, str(p.get("bullet_id", "")))),
        key=lambda p: find_item(structure, p["bullet_id"])["line"],
    )
    for proposal in ordered[:MAX_PROPOSALS]:
        item = find_item(structure, proposal["bullet_id"])
        rewritten = " ".join(str(proposal.get("rewritten") or "").split())
        if item["id"] in seen or not rewritten:
            continue
        seen.add(item["id"])
        after = f"{bullet_prefix(item)}{rewritten}"
        before = base_lines[item["line"]]
        if after.strip() == before.strip():
            continue
        flags = check_claims(structure, {
            "bullet_id": item["id"],
            "rewritten": rewritten,
            "source_bullet_ids": [str(i) for i in proposal.get("source_bullet_ids") or []],
        })
        status = "blocked" if flags else "pending"
        if status == "pending":
            draft_lines[item["line"]] = after
        changes.append({
            "id": f"change-{len(changes) + 1}",
            "kind": "replace",
            "original_start": item["line"],
            "original_end": item["line"] + 1,
            "before_lines": [before],
            "after_lines": [after],
            "status": status,
            "source": "llm_tailor",
            "bullet_id": item["id"],
            "jd_requirements": [str(r) for r in proposal.get("jd_requirements") or []],
            "source_bullet_ids": [str(i) for i in proposal.get("source_bullet_ids") or []],
            "flags": flags,
            "questions": [str(q) for q in proposal.get("new_facts_needed") or []],
        })
    return "\n".join(draft_lines), changes


def tailor_for_job(db: Session, *, user, resume, job, instruction: str | None = None):
    """Create a draft ResumeVersion of `resume` tailored to `job`. Raises LLMUnavailable."""
    from models.resume_version_model import ResumeVersion
    from services.matching_service import match_resume_to_job

    structure = resume.structure or parse_resume(resume.raw_text)
    job_description = job.description or ""
    parts = {
        "resume": _annotated_resume(structure),
        "job": f"{job.title} at {job.company}\n\n{job_description}",
    }
    if instruction:
        parts["instruction"] = instruction
    result = generate_json(
        system=TAILOR_SYSTEM_PROMPT,
        parts=parts,
        response_schema=TAILOR_SCHEMA,
        feature="resume_tailor",
        user_id=user.id,
        db=db,
    )
    content, changes = build_tailored_changes(
        structure, resume.raw_text, list(result.data.get("proposals") or [])
    )
    match = match_resume_to_job(content, job_description)
    version = ResumeVersion(
        id=str(uuid4()),
        user_id=user.id,
        resume_id=resume.id,
        job_id=job.id,
        job_description=job_description,
        base_content=resume.raw_text,
        content=content,
        changes=changes,
        approval_status="draft",
        provenance=result.provenance,
        requirements=match["requirements"],
        matched_skills=match["matched_skills"],
        missing_skills=match["missing_skills"],
        evidence_map=match["evidence_map"],
        project_suggestions=[],
        prompt_history=[{"instruction": instruction}] if instruction else [],
        template_mode="same_docx_template" if resume.file_type == "docx" else "clean_pdf",
    )
    db.add(version)
    db.commit()
    db.refresh(version)
    return version
