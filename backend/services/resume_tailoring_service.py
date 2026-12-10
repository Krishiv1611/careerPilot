import re

from services.matching_service import match_resume_to_job
from services.resume_structure import KNOWN_SECTION_HEADERS
from services.skill_extractor import SkillExtractor


_SECTION_HEADERS = {header.upper() for header in KNOWN_SECTION_HEADERS}
_REMOVE = re.compile(r"^(?:remove|delete)\s+(?:the\s+)?(.+?)(?:\s+line)?[.!]?$", re.IGNORECASE)
_MOVE_FIRST = re.compile(
    r"^(?:move|put)\s+(?:the\s+|my\s+)?(.+?)(?:\s+section)?\s+(?:first|to\s+the\s+top)[.!]?$",
    re.IGNORECASE,
)


def analyze_resume_for_job(resume_text, job_description):
    """Compare resume evidence with a job. Never rewrites the resume."""
    analysis = match_resume_to_job(resume_text, job_description)
    return {
        **analysis,
        "project_suggestions": build_project_suggestions(analysis["missing_skills"]),
    }


def find_unsupported_claims(original_text, candidate_text):
    extractor = SkillExtractor()
    original_skills, _ = extractor.extract_skills(original_text)
    candidate_skills, _ = extractor.extract_skills(candidate_text)

    original_numbers = set(re.findall(r"\d+(?:\.\d+)?", original_text))
    candidate_numbers = set(re.findall(r"\d+(?:\.\d+)?", candidate_text))

    return {
        "skills": sorted(set(candidate_skills) - set(original_skills)),
        "numbers": sorted(candidate_numbers - original_numbers),
    }


def edit_resume_text(original_text, current_text, instruction, job_description="", *,
                     db=None, user_id=None, settings=None):
    """Apply an edit instruction to `current_text`.

    Two deterministic commands are handled as rules ("remove <phrase>",
    "move <section> first"). Anything else is sent to the LLM, whose output must
    not add skills or numbers absent from `original_text`.

    Raises ValueError for refused/invalid edits and LLMUnavailable when AI is needed
    but unavailable. Returns an EditResult.
    """
    from services.ai_tailoring_service import EditResult, tailor_resume_with_ai

    instruction = instruction.strip()
    extractor = SkillExtractor()
    resume_skills, _ = extractor.extract_skills(original_text)
    instruction_skills, _ = extractor.extract_skills(instruction)
    unsupported_skills = sorted(set(instruction_skills) - set(resume_skills))
    if unsupported_skills and any(word in instruction.lower() for word in ("add", "include", "claim", "mention")):
        raise ValueError("Cannot add unsupported skills: " + ", ".join(unsupported_skills))

    remove_match = _REMOVE.match(instruction)
    if remove_match:
        target = remove_match.group(1).strip(" \"'")
        lines = _clean_lines(current_text)
        kept = [line for line in lines if target.lower() not in line.lower()]
        if len(kept) == len(lines):
            raise ValueError(f"No resume line contains: {target}")
        return EditResult(content="\n".join(kept), provenance="rule:remove-line")

    move_match = _MOVE_FIRST.match(instruction)
    if move_match:
        content = _move_section_first(current_text, move_match.group(1))
        return EditResult(content=content, provenance="rule:move-section")

    result = tailor_resume_with_ai(current_text, instruction, job_description,
                                   db=db, user_id=user_id, settings=settings)
    unsupported = find_unsupported_claims(original_text, result.content)
    if unsupported["skills"] or unsupported["numbers"]:
        claims = unsupported["skills"] + unsupported["numbers"]
        raise ValueError("That edit adds claims not supported by your resume: " + ", ".join(claims))
    return result


def _section_header(line):
    normalized = line.strip().rstrip(":").strip().upper()
    return normalized if normalized in _SECTION_HEADERS else None


def _move_section_first(text, target):
    lines = _clean_lines(text)
    preamble, sections = [], []
    for line in lines:
        if _section_header(line):
            sections.append([line])
        elif sections:
            sections[-1].append(line)
        else:
            preamble.append(line)

    wanted = target.strip().upper()
    matches = [
        index for index, section in enumerate(sections)
        if _section_header(section[0]) == wanted or _section_header(section[0]).endswith(" " + wanted)
    ]
    if not matches:
        raise ValueError(f"No section called '{target.strip()}' was found in this resume.")
    section = sections.pop(matches[0])
    return "\n".join(preamble + section + [line for rest in sections for line in rest])


def build_project_suggestions(missing_skills):
    return [
        {
            "kind": "future_project",
            "title": f"Build evidence for {skill}",
            "description": (
                f"Create a small, deployable project that uses {skill}. "
                "Add it to the resume only after the work exists and you can explain it."
            ),
            "skills": [skill],
        }
        for skill in missing_skills[:3]
    ]


def _clean_lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]
