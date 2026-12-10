import re

from services.skill_database import SKILL_ALIASES, SKILL_CATEGORIES, SKILL_VOCAB
from services.text_cleaner import TextCleaner


AMBIGUOUS_SKILLS = {"c", "r", "go", "swift", "rust", "express", "spring"}
SKILL_TERMS = set(SKILL_VOCAB)
SKILLS_HEADING = re.compile(
    r"^(?:(?:technical|key|core)\s+)?(?:skills?|tech(?:nology)?\s+stack|(?:programming\s+)?languages|frameworks)"
    r"(?:\s*:\s*(.*))?$",
    re.IGNORECASE,
)
EXPLICIT_TECH_CONTEXT = {
    "c": r"\bC\s*/\s*C\+\+|\b(?:in C|C\s+(?i:programming|language))\b(?![+#])",
    "r": r"\b(?:in R|R\s+(?i:programming|language|Studio))\b",
    "go": r"\b(?:(?i:golang)|in Go|Go\s+(?i:programming|language))\b",
    "swift": r"\b(?:in Swift|Swift\s+(?i:programming|language|developer)|SwiftUI)\b",
    "rust": r"\b(?:in Rust|Rust\s+(?i:programming|language|developer)|Rustlang)\b",
    "express": r"\bexpress(?:\s*\.\s*js|js)\b",
    "spring": r"\bspring\s+framework\b",
}
UNAMBIGUOUS_LANGUAGES = set(SKILL_CATEGORIES["programming_languages"]) - AMBIGUOUS_SKILLS
_LANGUAGES = "|".join(re.escape(skill) for skill in sorted(UNAMBIGUOUS_LANGUAGES, key=len, reverse=True))
_LANGUAGE_TOKEN = rf"(?i:{_LANGUAGES})(?![\w+#])"
_SINGLE_LANGUAGE = r"(?:C|R|Go)(?![\w+#])"
_LIST_SEPARATOR = r"\s*(?:,|/|\band\b)\s*"
ADJACENT_LANGUAGE = re.compile(
    rf"(?<!\w)(?:(?P<first>{_SINGLE_LANGUAGE}){_LIST_SEPARATOR}{_LANGUAGE_TOKEN}"
    rf"|{_LANGUAGE_TOKEN}{_LIST_SEPARATOR}(?P<second>{_SINGLE_LANGUAGE}))"
)


class SkillExtractor:
    """Deterministic skill extraction used by resumes, jobs, matches, and GitHub evidence."""

    def __init__(self, _api_key=None):
        self.embedder = None

    def normalize(self, skill):
        normalized = skill.lower().strip()
        return SKILL_ALIASES.get(normalized, normalized)

    def keyword_extract(self, text):
        text_lower = TextCleaner.clean_text(text).lower()
        found = []

        for skill in SKILL_VOCAB:
            if skill in AMBIGUOUS_SKILLS:
                continue
            pattern = rf"(?<![a-z0-9]){re.escape(skill.lower().strip())}(?![a-z0-9])"
            if re.search(pattern, text_lower):
                found.append(skill)
        return found + sorted(self._contextual_skills(text))

    def regex_extract(self, text):
        matches = re.findall(r"\b([a-zA-Z0-9\+\#\.\-]{2,20})\b", text)
        normalized = [self.normalize(match) for match in matches]
        return [skill for skill in normalized if skill in SKILL_VOCAB and skill not in AMBIGUOUS_SKILLS]

    def _contextual_skills(self, text):
        found = {
            skill for skill, pattern in EXPLICIT_TECH_CONTEXT.items()
            if re.search(pattern, text, re.IGNORECASE if skill in {"express", "spring"} else 0)
        }
        found.update((match.group("first") or match.group("second")).lower()
                     for match in ADJACENT_LANGUAGE.finditer(text))

        in_skill_section = False
        for raw_line in text.splitlines():
            line = TextCleaner.normalize_bullet(raw_line.strip()).removeprefix("- ")
            heading = SKILLS_HEADING.fullmatch(line)
            if heading:
                in_skill_section = True
                line = heading.group(1) or ""
            elif not line:
                in_skill_section = False

            terms = {self.normalize(term) for term in re.split(r"[,;/|]", line) if term.strip()}
            if in_skill_section or terms & UNAMBIGUOUS_LANGUAGES:
                found.update(terms & AMBIGUOUS_SKILLS)
            if terms and not terms & SKILL_TERMS:
                in_skill_section = False
        return found

    def categorize(self, skills):
        return {
            category: [skill for skill in skills if skill in category_skills]
            for category, category_skills in SKILL_CATEGORIES.items()
        }

    def extract_skills(self, text):
        cleaned = TextCleaner.clean_text(text)
        skills = self.keyword_extract(TextCleaner.normalize_unicode(text or "")) + self.regex_extract(cleaned)
        normalized_skills = sorted({self.normalize(skill) for skill in skills})
        return normalized_skills, self.categorize(normalized_skills)
