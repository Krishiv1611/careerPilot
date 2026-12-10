from services.outreach_service import generate_outreach_package
from services.skill_extractor import SkillExtractor

TECH_KEYWORDS = (
    "Python", "FastAPI", "React", "Docker", "PostgreSQL",
    "Redis", "TypeScript", "AWS", "SQL", "Git", "Go",
    "Java", "Node.js", "Kubernetes", "GraphQL", "Tailwind",
)


def generate_tailored_cover_letter(
    candidate_name: str,
    resume_text: str,
    job_title: str,
    company: str,
    job_description: str = "",
) -> dict:
    name = (candidate_name or "").strip() or "Candidate"
    employer = (company or "").strip() or "the hiring team"
    role = (job_title or "").strip() or "the open role"
    extractor = SkillExtractor()
    resume_skills, _ = extractor.extract_skills(resume_text)
    posting_skills, _ = extractor.extract_skills(job_description)
    supported = set(resume_skills)
    if job_description:
        supported.intersection_update(posting_skills)
    emphasis = [term for term in TECH_KEYWORDS if term.casefold() in supported][:3]
    context = f"My resume mentions {', '.join(emphasis)}. " if emphasis else ""
    letter = (
        f"Dear Hiring Team at {employer},\n\n"
        f"I'm interested in the {role} position. {context}"
        "I'd welcome the opportunity to discuss how my background relates to the role "
        f"and share examples of my work.\n\nThank you for your consideration.\n\nSincerely,\n{name}"
    )
    outreach = generate_outreach_package(role, employer, name)

    return {
        "provenance": "template",
        "cover_letter_text": letter,
        "outreach_note_300": outreach["linkedin_note"],
        "linkedin_connection_note": outreach["linkedin_note"],
        "alumni_casual_note": outreach["alumni_note"],
        "cold_email_pitch": outreach["cold_email"],
        "character_count": outreach["linkedin_char_count"],
        "screening_guidance": [
            {
                "question": f"Why do you want to join {employer}?",
                "how_to_answer": "Choose one responsibility from the posting and connect it to a genuine interest or something you have worked on.",
            },
            {
                "question": "Which project best demonstrates your fit for this role?",
                "how_to_answer": "Name an actual project. Explain what you personally did and describe an outcome you can substantiate.",
            },
            {
                "question": "How did you check that your work behaved as expected?",
                "how_to_answer": "Describe a check you performed, what it revealed, and how you acted on the result.",
            },
        ],
    }
