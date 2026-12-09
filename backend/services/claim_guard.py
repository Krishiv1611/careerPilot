"""Claim-level truth guard for rewritten resume lines.

A rewrite may only use facts present in the resume lines it cites:
- every number must appear in a cited line (not merely somewhere in the resume),
- every capitalized name (employer, product, title) must appear in a cited line,
- every vocabulary skill must appear in a cited line,
- it must cite at least one existing line.
"""
import re

from services.resume_structure import find_item, item_text
from services.skill_extractor import SkillExtractor


_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9&+#.-]*")
_SENTENCE_BREAK = re.compile(r"[.!?;:]\s*$")


def _flag(kind: str, span: str, message: str) -> dict:
    return {"kind": kind, "span": span, "message": message}


def _capitalized_tokens(text: str) -> list[str]:
    """Capitalized words that are not the first word of a sentence."""
    tokens = []
    for match in _WORD.finditer(text):
        word = match.group(0).rstrip(".")
        before = text[:match.start()]
        sentence_start = not before.strip() or _SENTENCE_BREAK.search(before)
        if word[:1].isupper() and not sentence_start:
            tokens.append(word)
    return tokens


def check_claims(source: dict, proposal: dict) -> list[dict]:
    cited_ids = proposal.get("source_bullet_ids") or []
    cited_items = [find_item(source, item_id) for item_id in cited_ids]
    flags: list[dict] = []
    if not cited_ids or any(item is None for item in cited_items):
        flags.append(_flag("missing_source", ", ".join(cited_ids) or "(none)",
                           "Every rewrite must cite the resume line it is based on."))
    cited_text = " ".join(item_text(item) for item in cited_items if item)
    cited_lower = cited_text.lower()
    rewritten = proposal.get("rewritten") or ""

    cited_numbers = set(_NUMBER.findall(cited_text))
    for number in dict.fromkeys(_NUMBER.findall(rewritten)):
        if number not in cited_numbers:
            flags.append(_flag("number", number, f"{number} does not appear in the cited resume line."))

    extractor = SkillExtractor()
    rewritten_skills, _ = extractor.extract_skills(rewritten)
    cited_skills, _ = extractor.extract_skills(cited_text)
    new_skills = sorted(set(rewritten_skills) - set(cited_skills))
    for skill in new_skills:
        flags.append(_flag("skill", skill, f"{skill} is not mentioned in the cited resume line."))

    skill_words = {skill.lower() for skill in rewritten_skills}
    for token in dict.fromkeys(_capitalized_tokens(rewritten)):
        lowered = token.lower()
        if lowered in skill_words:
            continue
        if not re.search(rf"(?<![a-z0-9]){re.escape(lowered)}(?![a-z0-9])", cited_lower):
            flags.append(_flag("entity", token, f"{token} is not mentioned in the cited resume line."))
    return flags
