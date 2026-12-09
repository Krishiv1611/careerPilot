"""AI-assisted resume edits.

Free-form edit instructions go to the shared LLM client. There is no
rule-based imitation of AI: when the model is unavailable the caller gets
`LLMUnavailable` and the UI says so.
"""
from dataclasses import dataclass

from sqlalchemy.orm import Session

from config import Settings
from services.llm_client import LLMUnavailable, generate_json
from services.resume_tailoring_service import find_unsupported_claims


EDIT_SYSTEM_PROMPT = (
    "You edit a student's resume exactly as instructed. "
    "Use only facts present in the resume: never add tools, employers, titles, metrics, "
    "percentages, or experiences that are not already there. "
    "Keep every section and its order unless the instruction says otherwise. "
    "Keep the name and contact lines at the top unchanged. "
    "Return the complete edited resume text in `content` and one short sentence in `summary`."
)

EDIT_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "content": {"type": "STRING"},
        "summary": {"type": "STRING"},
    },
    "required": ["content", "summary"],
}


@dataclass
class EditResult:
    content: str
    provenance: str
    summary: str = ""


def truth_guard_check(original_text: str, candidate_text: str) -> tuple[bool, list[str]]:
    """Verify candidate text does not add skills or numbers absent from the original."""
    unsupported = find_unsupported_claims(original_text, candidate_text)
    reasons = []
    if unsupported["skills"]:
        reasons.append("Unsupported skills: " + ", ".join(unsupported["skills"]))
    if unsupported["numbers"]:
        reasons.append("Unsupported numbers: " + ", ".join(unsupported["numbers"]))
    return not reasons, reasons


def tailor_resume_with_ai(
    resume_text: str,
    instruction: str,
    job_description: str = "",
    *,
    db: Session | None = None,
    user_id: int | None = None,
    settings: Settings | None = None,
) -> EditResult:
    """Apply a free-form instruction with the LLM. Raises LLMUnavailable."""
    result = generate_json(
        system=EDIT_SYSTEM_PROMPT,
        parts={
            "resume": resume_text,
            "job": job_description or "(no job description linked)",
            "instruction": instruction,
        },
        response_schema=EDIT_SCHEMA,
        feature="resume_edit",
        user_id=user_id,
        db=db,
        settings=settings,
    )
    content = str(result.data.get("content") or "").strip()
    if not content:
        raise LLMUnavailable("invalid_output", "model returned an empty resume")
    return EditResult(content=content, provenance=result.provenance,
                      summary=str(result.data.get("summary") or ""))
