import re

from services.skill_extractor import SkillExtractor

BURNOUT_PATTERNS = [
    (r"\bwork\s+hard[,\s]+play\s+hard\b", "The posting says 'work hard, play hard'. Ask about normal working hours."),
    (r"\bwear\s+many\s+hats\b", "The posting says 'wear many hats'. Ask which duties belong to the role."),
    (r"\bweekend\s+availability\b", "Weekend availability is mentioned. Ask how often it is expected."),
    (r"\bcrunch\s+time\b", "Crunch time is mentioned. Ask how often deadlines change the schedule."),
    (r"\b(?:rockstar|ninja|wizard|guru)\b", "The posting uses informal labels like 'rockstar'. Ask about the day-to-day work."),
    (r"\b24\s*/?\s*7\s+(?:availability|support|on[- ]call)\b", "24/7 coverage is mentioned. Ask about on-call rotations."),
    (r"\burgent\s+hiring\b", "The posting mentions urgent hiring. Confirm the timeline and start date."),
]

DISGUISED_ROLE_PATTERNS = [
    (r"\b(?:cold\s+calling|telecalling|telesales)\b", "Cold calling or telesales is mentioned. Ask how much time the role spends on sales."),
    (r"\b(?:lead\s+generation|business\s+development\s+executive)\b", "Lead generation or business development is mentioned. Confirm the primary duties."),
    (r"\bdoor\s+to\s+door\b", "Door-to-door work is mentioned. Ask about field sales duties."),
    (r"\b100%\s*commission\b|\bcommission\s+based\s+pay\b", "Commission pay is mentioned. Ask whether there is a guaranteed base salary."),
    (r"\bperformance\s+based\s+(?:stipend|pay)\s+after\b", "The posting mentions performance-based pay. Confirm the amount and when it starts."),
]

GREEN_FLAG_PATTERNS = [
    (r"\b(?:mentored|mentorship|guidance)\s+by\s+senior\b", "Mentorship by senior staff"),
    (r"\bhealth\s+insurance\b", "Health insurance"),
    (r"\bflexible\s+(?:working\s+hours|hours|schedule)\b", "Flexible working hours"),
    (r"\blearning\s+(?:budget|and\s+development|stipend)\b", "Learning and development support"),
]


def audit_job_reality(title: str, description: str, company: str = "") -> dict:
    """Audit a job posting for ghost job signals, tech stack overload, burnout culture, and disguised roles."""
    text = f"{title} {description} {company}".lower()
    red_flags = []
    green_flags = []

    score = 85

    # 1. Disguised Role & Unpaid Trial Check
    for pattern, desc in DISGUISED_ROLE_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            red_flags.append(desc)
            score -= 35

    # 2. Burnout & Culture Check
    burnout_count = 0
    for pattern, desc in BURNOUT_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            red_flags.append(desc)
            burnout_count += 1
            score -= 12

    # 3. Tech Stack Overload Check
    extractor = SkillExtractor()
    extracted_skills, _ = extractor.extract_skills(description)
    is_junior = any(j in title.lower() for j in ["junior", "entry", "fresher", "intern", "associate", "graduate", "0-1", "0-2"])
    if is_junior and len(extracted_skills) >= 10:
        red_flags.append(
            f"The text mentions {len(extracted_skills)} technologies. Ask which ones are required for this entry-level role."
        )
        score -= 25
    elif len(extracted_skills) >= 14:
        red_flags.append(
            f"The text mentions {len(extracted_skills)} technologies. Ask which ones the team uses day to day."
        )
        score -= 20
    elif 2 <= len(extracted_skills) <= 6:
        green_flags.append(f"{len(extracted_skills)} technologies mentioned in the description")

    # 4. Mentorship & Health Signals
    for pattern, desc in GREEN_FLAG_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            green_flags.append(desc)
            score += 5

    # 5. Ghost Job & Stale Indicators
    ghost_risk = "Low"
    incomplete_description = len(description.split()) < 35
    agency_mention = bool(re.search(r"\b(?:confidential|agency)\b", text))
    if agency_mention or incomplete_description:
        ghost_risk = "High"
        score -= 25
        if incomplete_description:
            red_flags.append("The available description is under 35 words. Ask for the full posting.")
        if agency_mention:
            red_flags.append("The text mentions an agency or uses the word 'confidential'. Confirm who is hiring.")
    elif "pipeline" in text and "immediate" in text:
        ghost_risk = "Moderate"
        score -= 12
        red_flags.append("The text mentions a hiring pipeline and says 'immediate'. Ask whether there is a current opening.")
    elif score < 50:
        ghost_risk = "High"
    elif score < 70 or burnout_count >= 2:
        ghost_risk = "Moderate"

    final_score = max(10, min(100, score))

    if final_score >= 75:
        verdict = "High Quality"
    elif final_score >= 50:
        verdict = "Proceed with Caution"
    else:
        verdict = "High-Risk Post"

    return {
        "role_health_score": final_score,
        "health_verdict": verdict,
        "red_flags": red_flags,
        "green_flags": green_flags,
        "ghost_job_risk": ghost_risk,
        "detected_tech_count": len(extracted_skills),
    }
