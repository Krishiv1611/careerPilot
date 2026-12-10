import re

from services.skill_extractor import SkillExtractor


FLAG_PATTERNS = (
    ("work_hard_play_hard", r"\bwork\s+hard[,\s]+play\s+hard\b", "Ask about normal working hours."),
    ("many_hats", r"\bwear\s+many\s+hats\b", "Ask which duties belong to the role."),
    ("weekend_availability", r"\bweekend\s+availability\b", "Ask how often weekend work is expected."),
    ("crunch_time", r"\bcrunch\s+times?\b", "Ask how often deadlines change the schedule."),
    ("informal_title", r"\b(?:rockstar|ninja|wizard|guru)\b", "Ask about the day-to-day work."),
    ("always_on", r"\b24\s*/?\s*7\s+(?:availability|support|on[- ]call)\b", "Ask about on-call rotations."),
    ("urgent_hiring", r"\burgent\s+hiring\b", "Confirm the hiring timeline and start date."),
    ("cold_calling", r"\b(?:cold\s+calling|telecalling|telesales)\b", "Ask how much time the role spends on sales."),
    ("lead_generation", r"\b(?:lead\s+generation|business\s+development\s+executive)\b", "Confirm the primary duties."),
    ("field_sales", r"\bdoor\s+to\s+door\b", "Ask about field sales duties."),
    ("commission_pay", r"\b100%\s*commission\b|\bcommission[-\s]+based\s+pay\b", "Ask whether there is a guaranteed base salary."),
    ("performance_pay", r"\bperformance[-\s]+based\s+(?:stipend|pay)\s+after\b", "Confirm the amount and when it starts."),
)

DETAIL_PATTERNS = (
    ("mentorship", r"\b(?:mentored|mentorship|guidance)\s+by\s+senior\b", "Mentorship by senior staff"),
    ("health_insurance", r"\bhealth\s+insurance\b", "Health insurance mentioned"),
    ("flexible_hours", r"\bflexible\s+(?:working\s+hours|hours|schedule)\b", "Flexible working hours mentioned"),
    ("learning_support", r"\blearning\s+(?:budget|and\s+development|stipend)\b", "Learning and development support mentioned"),
)


def audit_posting(job: dict) -> dict:
    """Return observations and follow-up questions grounded in the posting."""
    title = job.get("title") or ""
    description = job.get("description") or ""
    company = job.get("company") or ""
    posting_text = f"{title}\n{description}"
    checks = []

    for status, patterns in (("flag", FLAG_PATTERNS), ("ok", DETAIL_PATTERNS)):
        for check_id, pattern, label in patterns:
            match = re.search(pattern, posting_text, re.IGNORECASE)
            if match:
                checks.append({"id": check_id, "label": label, "status": status, "evidence": match.group()})

    for field in (company, title):
        if re.search(r"\bconfidential\b", field, re.IGNORECASE):
            checks.append({"id": "confidential_employer", "label": "Confirm who is hiring.",
                           "status": "flag", "evidence": field})
            break

    word_count = len(description.split())
    if not word_count:
        checks.append({"id": "description_missing", "label": "Ask for the full posting.",
                       "status": "unknown", "evidence": None})
    elif word_count < 35:
        checks.append({"id": "description_short", "label": "The available description is under 35 words. Ask for the full posting.",
                       "status": "flag", "evidence": f"{word_count} words"})

    skills, categories = SkillExtractor().extract_skills(description)
    technologies = set(skills) - set(categories.get("soft_skills", []))
    junior = re.search(r"\b(?:junior|entry[- ]level|fresher|intern|associate|graduate|0-[12])\b", title, re.IGNORECASE)
    if len(technologies) >= (10 if junior else 14):
        checks.append({"id": "many_technologies", "label": "Ask which technologies are required for this role.",
                       "status": "flag", "evidence": ", ".join(sorted(technologies))})

    return {"checks": checks}


def get_posting_checks(job) -> dict:
    if job.job_health is not None:
        return job.job_health
    return audit_posting({"title": job.title, "description": job.description, "company": job.company})
