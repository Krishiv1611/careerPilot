import re

from services.ats_scorer_service import evaluate_resume_checks
from services.job_discovery_service import is_fresher_job
from services.skill_database import SKILL_ALIASES
from services.skill_extractor import AMBIGUOUS_SKILLS, SKILLS_HEADING, SKILL_TERMS, SkillExtractor


def match_resume_to_job(resume_text, job_description, job_title=""):
    resume_text = resume_text or ""
    job_description = job_description or ""
    extractor = SkillExtractor()
    resume_skills, _ = extractor.extract_skills(resume_text)
    job_skills, _ = extractor.extract_skills(job_description)
    must_have_skills = _extract_must_have_skills(job_description, extractor)
    job_skills = sorted(set(job_skills) | set(must_have_skills))

    matched_skills = sorted(set(resume_skills) & set(job_skills))
    missing_skills = sorted(set(job_skills) - set(resume_skills))
    missing_must_haves = sorted(set(must_have_skills) - set(resume_skills))
    hard_blockers = missing_must_haves
    preferred_gaps = sorted(set(missing_skills) - set(missing_must_haves))
    evidence_map = _evidence_map(resume_text, matched_skills, extractor)

    reasons = []
    if missing_must_haves:
        reasons.append("Missing must-have skills: " + ", ".join(missing_must_haves))
    if _requires_senior_experience(job_description, job_title=job_title):
        reasons.append("The job asks for senior-level experience or more than two years of experience.")

    if reasons:
        eligibility_status = "not_eligible"
    elif not job_skills:
        eligibility_status = "needs_review"
        reasons.append("No structured requirements were detected; review the original job page.")
    else:
        eligibility_status = "eligible"
        reasons.append("No blocking requirement was detected from the available text.")

    coverage = round((len(matched_skills) / len(job_skills)) * 100) if job_skills else 0
    return {
        "eligibility_status": eligibility_status,
        "eligibility_reasons": reasons,
        "coverage_percent": coverage,
        "requirements": job_skills,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "must_have_skills": must_have_skills,
        "missing_must_haves": missing_must_haves,
        "hard_blockers": hard_blockers,
        "preferred_gaps": preferred_gaps,
        "evidence_map": evidence_map,
        **evaluate_resume_checks(resume_text, required_skills=must_have_skills, missing_required=missing_must_haves),
    }



def _extract_must_have_skills(job_description, extractor):
    texts = []

    # 1. Multiline requirements sections
    section_pattern = (
        r"(?:(?:^|\n)\s*(?:requirements?|qualifications?|must[- ]haves?|"
        r"what you(?:'ll| will) need|minimum qualifications?|basic qualifications?)[:\s]*\n)"
        r"([\s\S]*?)(?=(?:\n\s*(?:nice to have|preferred|bonus|plus|benefits|about (?:us|the company)|responsibilities)\b|\n\s*\n\s*\n|\Z))"
    )
    for match in re.findall(section_pattern, job_description, flags=re.IGNORECASE):
        texts.append("Skills:\n" + match)

    # 2. Inline requirements statements
    inline_matches = re.findall(
        r"(?:must have|required|requirements?\s*:)([^.\n]+)",
        job_description,
        flags=re.IGNORECASE,
    )
    texts.extend("Skills: " + match.strip() for match in inline_matches)

    must_have_text = "\n".join(texts)
    skills, _ = extractor.extract_skills(must_have_text)
    return skills


def _requires_senior_experience(job_description, job_title=""):
    return not is_fresher_job(job_title, job_description)


def _evidence_map(resume_text, matched_skills, extractor):
    evidence = {skill: [] for skill in matched_skills}
    if not evidence:
        return evidence

    contextual = AMBIGUOUS_SKILLS.intersection(matched_skills)
    patterns = {}
    for skill in set(matched_skills) - contextual:
        labels = [skill, *(alias for alias, canonical in SKILL_ALIASES.items() if canonical == skill)]
        patterns[skill] = re.compile(
            r"(?<![a-z0-9])(?:" + "|".join(map(re.escape, labels)) + r")(?![a-z0-9+#])",
            re.IGNORECASE,
        )

    in_skill_section = False
    seen = set()
    for line in resume_text.splitlines():
        text = line.strip()
        if not text:
            in_skill_section = False
            continue
        if text in seen:
            continue
        seen.add(text)

        skills = {skill for skill, pattern in patterns.items() if pattern.search(text)}
        if contextual:
            heading = SKILLS_HEADING.fullmatch(text)
            list_item = text.removeprefix("- ")
            source = f"Skills: {list_item}" if in_skill_section and not heading else text
            skills.update(contextual & extractor.contextual_skills(source))
            terms = {extractor.normalize(term) for term in re.split(r"[,;/|]", list_item)}
            in_skill_section = bool(heading or (in_skill_section and terms & SKILL_TERMS))

        for skill in skills:
            if len(evidence[skill]) < 3:
                evidence[skill].append(text)
    return evidence
