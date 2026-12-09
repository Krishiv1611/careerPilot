from urllib.parse import quote

from services.growth_blueprint_database import get_skill_blueprint
from services.matching_service import match_resume_to_job
from services.skill_extractor import SkillExtractor


CLOSED_OUTCOMES = {
    "rejected": "Marked rejected. CareerPilot has no confirmed reason from the employer.",
    "withdrawn": "Marked withdrawn.",
    "ghosted": "Marked as no response. CareerPilot has no confirmed outcome from the employer.",
}


def run_application_autopsy(
    resume_text: str,
    job_description: str,
    application_notes: str = "",
    status: str = "rejected",
) -> dict:
    """Compare the available documents and surface gaps as reviewable evidence."""
    outcome = CLOSED_OUTCOMES.get(status.strip().lower())
    review = {
        "mode": "post_mortem" if outcome else "pre_mortem",
        "outcome_summary": outcome,
        "application_notes": application_notes.strip() or None,
        "summary": "A resume and job description are needed to compare requirements.",
        "gaps": [],
    }
    if not resume_text.strip() or not job_description.strip():
        return review

    match = match_resume_to_job(resume_text, job_description)
    required = set(match["missing_must_haves"])
    missing = sorted(match["missing_skills"], key=lambda skill: (skill not in required, skill))
    if not missing:
        review["summary"] = (
            "Every recognized skill in the job description also appears in the resume."
            if match["requirements"]
            else "No skills from the CareerPilot catalog were identified in this job description."
        )
        return review

    posting_excerpts = {}
    extractor = SkillExtractor()
    for line in job_description.splitlines():
        if not line.strip():
            continue
        skills, _ = extractor.extract_skills(line)
        for skill in skills:
            posting_excerpts.setdefault(skill, line.strip())

    review["summary"] = (
        "These skills appear in the job description and were not found in the resume. "
        "Add a concrete example for any skill you already have."
    )
    for skill in missing:
        blueprint = get_skill_blueprint(skill)
        review["gaps"].append({
            "skill": skill,
            "required": skill in required,
            "posting_excerpt": posting_excerpts.get(skill),
            "blueprint": {
                "title": blueprint["title"],
                "url": f"/growth?skill={quote(blueprint['skill'], safe='')}",
            } if blueprint else None,
        })
    return review
