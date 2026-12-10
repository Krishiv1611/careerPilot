import re

from services.ats_pdf_service import parse_resume_sections
from services.resume_text_signals import BULLET_MARKER, MEASURE_PATTERN


ACTION_VERBS = {
    "accelerated", "analyzed", "architected", "authored", "automated", "built", "created", "deployed",
    "designed", "developed", "engineered", "implemented", "increased", "integrated", "launched", "optimized",
    "orchestrated", "programmed", "reduced", "refactored", "scaled", "spearheaded",
}
EMAIL = re.compile(r"\b[^\s@|]+@[^\s@|]+\.[^\s@|]+\b")


def evaluate_resume_checks(resume_text: str, *, required_skills: list[str], missing_required: list[str]) -> dict:
    """Report individual checks and the percentage that passed for this text."""
    sections = parse_resume_sections(resume_text) if resume_text.strip() else {}
    headings = set(sections.get("sections", {}))
    bullets = [BULLET_MARKER.sub("", line, count=1) for line in resume_text.splitlines() if BULLET_MARKER.match(line)]
    first_words = [re.match(r"[A-Za-z]+", bullet.strip()) for bullet in bullets]
    checks = [
        _check("name", "Name", bool(sections.get("name")), "Use a separate line for your name."),
        _check("email", "Contact email", bool(EMAIL.search(sections.get("contact") or "")),
               "Include a plain-text email address in the contact section."),
        _check("experience_or_projects", "Experience or projects section",
               bool(headings & {"EXPERIENCE", "WORK EXPERIENCE", "PROJECTS", "PERSONAL PROJECTS"}),
               "Use an explicit Experience or Projects heading."),
        _check("skills_section", "Skills section", bool(headings & {"TECHNICAL SKILLS", "SKILLS", "SKILLS & ABILITIES"}),
               "Use a separate Skills heading."),
        _check("education_section", "Education section", "EDUCATION" in headings,
               "Use a separate Education heading."),
        _check("bullets", "Experience or project bullets", bool(bullets), "Use separate bullet lines for your work."),
        _check("action_verbs", "Bullet starts with an action verb",
               any(word and word.group().lower() in ACTION_VERBS for word in first_words),
               "Start a bullet with a verb that describes your contribution."),
        _check("measurements", "Bullet includes a measurement", any(MEASURE_PATTERN.search(line) for line in bullets),
               "Include a measurement where you have evidence to support it."),
    ]
    if required_skills:
        checks.append(_check("required_skills", "Detected must-have skills in the resume", not missing_required,
                             "Missing from the resume: " + ", ".join(missing_required) if missing_required
                             else "All detected must-have skills appear in the resume."))
    return {"resume_checks": checks, "resume_check_score": round(100 * sum(check["passed"] for check in checks) / len(checks))}


def _check(check_id: str, label: str, passed: bool, detail: str) -> dict:
    return {"id": check_id, "label": label, "passed": passed, "detail": detail}
