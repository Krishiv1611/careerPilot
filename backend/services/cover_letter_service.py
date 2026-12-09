import re

from services.outreach_service import generate_outreach_package

TECH_KEYWORDS = (
    "Python", "FastAPI", "React", "Docker", "PostgreSQL",
    "Redis", "TypeScript", "AWS", "SQL", "Git", "Go",
    "Java", "Node.js", "Kubernetes", "GraphQL", "Tailwind",
)


def _mentions(text: str, term: str) -> bool:
    return re.search(r"(?<![\w-])" + re.escape(term) + r"(?![\w-])", text, re.IGNORECASE) is not None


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
    resume_terms = [term for term in TECH_KEYWORDS if _mentions(resume_text or "", term)]
    shared_terms = [term for term in resume_terms if _mentions(job_description or "", term)]
    emphasis = shared_terms[:3] if job_description else resume_terms[:3]
    context = f"My resume includes work involving {', '.join(emphasis)}. " if emphasis else ""
    letter = (
        f"Dear Hiring Team at {employer},\n\n"
        f"I'm interested in the {role} position. {context}"
        "I'd welcome the opportunity to discuss how my background relates to the role "
        f"and share examples of my work.\n\nThank you for your consideration.\n\nSincerely,\n{name}"
    )
    outreach = generate_outreach_package(role, employer, name)

    return {
        "cover_letter_text": letter,
        "outreach_note_300": outreach["linkedin_note"],
        "linkedin_connection_note": outreach["linkedin_note"],
        "alumni_casual_note": outreach["alumni_note"],
        "cold_email_pitch": outreach["cold_email"],
        "character_count": outreach["linkedin_char_count"],
        "screening_answers": [
            {
                "question": f"Why do you want to join {employer}?",
                "answer": "Choose one responsibility from the posting and connect it to a genuine interest or something you have worked on.",
            },
            {
                "question": "Which project best demonstrates your fit for this role?",
                "answer": "Name an actual project. Explain what you personally did and describe an outcome you can substantiate.",
            },
            {
                "question": "How did you check that your work behaved as expected?",
                "answer": "Describe a check you performed, what it revealed, and how you acted on the result.",
            },
        ],
    }
