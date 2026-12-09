import re

from services.matching_service import match_resume_to_job
from services.resume_text_signals import BULLET_MARKER, MEASURE_PATTERN

WORDING_CHECKS = {
    "hardworking": "Describe work you completed and the outcome you can explain.",
    "passionate": "Name a project or contribution that demonstrates your interest.",
    "self-starter": "Describe what you initiated and what you were responsible for.",
    "team player": "Explain your contribution to a specific collaboration.",
    "detail-oriented": "Name a quality check, review, or defect you handled.",
    "quick learner": "Explain what you learned and how you used it in practice.",
    "results-driven": "Describe the actual outcome of your work and how you measured it.",
    "enthusiastic": "Use a concrete example of work you chose to pursue.",
    "go-getter": "Describe a specific improvement you took the initiative to make.",
}
WORDING_PATTERN = re.compile(
    r"\b(?:" + "|".join(map(re.escape, WORDING_CHECKS)) + r")\b", re.IGNORECASE
)



def analyze_recruiter_xray(resume_text: str, job_description: str = "") -> dict:
    """Return text-backed feedback for a candidate's current resume draft."""
    lines = (resume_text or "").splitlines()
    wording_findings = []
    measured_bullets = []
    bullets_count = 0

    for line_number, line in enumerate(lines, start=1):
        for match in WORDING_PATTERN.finditer(line):
            wording_findings.append({
                "term": match.group(),
                "line_number": line_number,
                "excerpt": line[max(0, match.start() - 90):match.end() + 90].strip(),
                "suggestion": WORDING_CHECKS[match.group().lower()],
            })

        marker = BULLET_MARKER.match(line)
        if marker:
            bullets_count += 1
            measures = [value.strip() for value in MEASURE_PATTERN.findall(line[marker.end():])]
            if measures:
                measured_bullets.append({
                    "line_number": line_number,
                    "excerpt": line.strip(),
                    "measures": measures,
                })

    match = match_resume_to_job(resume_text, job_description)
    return {
        "wording_findings": wording_findings,
        "measured_bullets": measured_bullets,
        "bullets_count": bullets_count,
        "job_alignment": {
            "has_target": bool(job_description.strip()),
            "matched_skills": [
                {"skill": skill, "excerpts": match["evidence_map"][skill]}
                for skill in match["matched_skills"]
            ],
            "required_gaps": match["missing_must_haves"],
            "other_gaps": match["preferred_gaps"],
        },
        "ats_diagnostic": match["ats_diagnostic"],
    }
