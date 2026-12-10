def _limit_note(note: str, limit: int) -> str:
    if len(note) <= limit:
        return note
    return note[:limit - 3].rstrip() + "..."


def generate_outreach_package(
    job_title: str,
    company_name: str,
    candidate_name: str = "Candidate",
    key_skills: list[str] | None = None,
    recruiter_name: str | None = None,
) -> dict:
    """Draft outreach from candidate-provided details."""
    role = job_title.strip() or "the open role"
    company = company_name.strip() or "your team"
    recruiter = (recruiter_name or "").strip() or "there"
    skills = ", ".join(skill.strip() for skill in (key_skills or [])[:2] if skill.strip())
    background = f" My background includes {skills}." if skills else ""

    note = _limit_note(
        f"Hi {recruiter}, I'm interested in the {role} opportunity at {company}.{background} I'd like to connect and learn more about the team.",
        299,
    )
    alumni_note = _limit_note(
        f"Hi {recruiter}, I'm exploring opportunities at {company} and would appreciate hearing about your experience there.",
        199,
    )
    return {
        "provenance": "template",
        "linkedin_note": note,
        "linkedin_char_count": len(note),
        "alumni_note": alumni_note,
        "alumni_char_count": len(alumni_note),
        "cold_email": {
            "subject": f"{role} at {company} | {candidate_name}",
            "body": (
                f"Hi {recruiter},\n\nI'm writing about the {role} opportunity at {company}.{background} "
                f"I'd welcome a chance to learn more about the role and share relevant work.\n\nThank you,\n{candidate_name}"
            ),
        },
        "follow_up_note": (
            f"Hi {recruiter},\n\nI wanted to follow up on my interest in the {role} opportunity at {company}. "
            f"Please let me know if I can share any additional details.\n\nThanks,\n{candidate_name}"
        ),
    }
