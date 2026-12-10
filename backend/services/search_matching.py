"""Deterministic relevance checks for job search results.

These decide whether a posting answers the user's query: every role word must
appear in the title (with common synonyms), the location must match the
posting's structured location, and an engineering search never returns sales
or recruiting roles.
"""
import re


# Multi-word phrases are rewritten to a single canonical token before matching.
_PHRASES = [
    (r"\bsoftware development engineer\b", "sde"),
    (r"\bsoftware engineer(?:ing)?\b", "swe"),
    (r"\bmachine learning\b", "ml"),
    (r"\bartificial intelligence\b", "ai"),
    (r"\bfull[\s-]?stack\b", "fullstack"),
    (r"\bback[\s-]?end\b", "backend"),
    (r"\bfront[\s-]?end\b", "frontend"),
    (r"\bdev[\s-]?ops\b", "devops"),
    (r"\bdata scientist\b", "datascientist"),
    (r"\bdata science\b", "datascientist"),
]
_TOKEN_SYNONYMS = {
    "developer": "dev", "development": "dev", "dev": "dev",
    "engineer": "eng", "engineering": "eng", "eng": "eng",
    "internship": "intern", "interns": "intern", "intern": "intern", "trainee": "intern",
    "golang": "go", "js": "javascript", "nodejs": "node", "node.js": "node",
}
_STOPWORDS = {"a", "an", "and", "the", "for", "of", "in", "at", "role", "job", "jobs", "position", "opening",
              "fresher", "freshers", "entry", "level", "junior", "jr", "graduate", "new", "grad"}

_CITY_ALIASES = {
    "bangalore": "bengaluru", "bengaluru": "bengaluru",
    "bombay": "mumbai", "mumbai": "mumbai",
    "gurgaon": "gurugram", "gurugram": "gurugram",
    "madras": "chennai", "chennai": "chennai",
    "calcutta": "kolkata", "kolkata": "kolkata",
    "delhi": "delhi", "new delhi": "delhi", "ncr": "delhi",
}
_REMOTE_WORDS = {"remote", "anywhere", "work from home", "wfh"}

_ENGINEERING_WORDS = {"eng", "dev", "swe", "sde", "programmer", "data", "analyst", "ml", "ai", "backend",
                      "frontend", "fullstack", "devops", "datascientist", "qa", "sre", "cloud", "python",
                      "java", "javascript", "react", "node", "go", "intern", "security", "android", "ios"}
_NON_ENGINEERING_TITLE = re.compile(
    r"\b(sales|account executive|account manager|business development|recruit(er|ing|ment)|talent acquisition|"
    r"customer (support|success|service)|marketing|telecaller|bpo|counsel?lor)\b",
    re.IGNORECASE,
)

JOB_BOARD_NAMES = {"linkedin", "naukri", "naukri.com", "internshala", "indeed", "wellfound", "angellist",
                   "cutshort", "instahyre", "glassdoor", "foundit", "monster", "shine", "apna", "hirist",
                   "unstop", "timesjobs", "google", "jobs", "careers"}


def _tokens(text: str) -> set[str]:
    lowered = (text or "").lower()
    for pattern, replacement in _PHRASES:
        lowered = re.sub(pattern, f" {replacement} ", lowered)
    words = re.findall(r"[a-z0-9.+#]+", lowered)
    return {_TOKEN_SYNONYMS.get(word, word) for word in words if word not in _STOPWORDS}


def title_matches(role: str, title: str) -> bool:
    """Every meaningful word of the role (after synonyms) appears in the title."""
    wanted = _tokens(role)
    if not wanted:
        return True
    have = _tokens(title)
    if "swe" in wanted and "sde" in have:
        have = have | {"swe"}
    if "sde" in wanted and "swe" in have:
        have = have | {"sde"}
    return wanted <= have


def _place(text: str) -> str:
    lowered = (text or "").lower().strip()
    for alias, canonical in _CITY_ALIASES.items():
        lowered = re.sub(rf"\b{re.escape(alias)}\b", canonical, lowered)
    return lowered


def location_matches(query_location: str | None, job: dict) -> bool:
    if not query_location or not query_location.strip():
        return True
    wanted = _place(query_location)
    locations = [_place(place) for place in [job.get("location"), *(job.get("additional_locations") or [])] if place]
    remote = job.get("is_remote")
    if remote is None:
        remote = any(re.search(rf"\b{re.escape(word)}\b", place) for word in _REMOTE_WORDS for place in locations)
    if wanted in _REMOTE_WORDS:
        return bool(remote)
    if remote:
        return True
    wanted_parts = [part.strip() for part in re.split(r"[,/]", wanted) if part.strip()]
    return any(re.search(rf"\b{re.escape(part)}\b", place) for part in wanted_parts for place in locations)


def role_family_allows(role: str, title: str) -> bool:
    """An engineering-style search never returns sales/recruiting/support titles."""
    if not _NON_ENGINEERING_TITLE.search(title or ""):
        return True
    if _NON_ENGINEERING_TITLE.search(role or ""):
        return True
    return not (_tokens(role) & _ENGINEERING_WORDS)


def split_title_and_company(raw_title: str) -> tuple[str, str | None]:
    """Split a search-result title into (job title, company), never returning a job board as company."""
    text = re.sub(r"\s*[-|–—]\s*\d+\s*(?:to|-)\s*\d+\s*(?:years?|yrs?)\b", "", raw_title or "", flags=re.IGNORECASE)
    text = re.sub(r"\s*[-|–—]\s*(?:naukri\.com|linkedin|indeed(?:\.com)?|internshala|glassdoor)\s*$", "",
                  text, flags=re.IGNORECASE).strip()

    hiring = re.match(r"^(?P<company>.+?)\s+(?:is\s+)?hiring\s+(?:a\s+|an\s+)?(?P<title>.+?)(?:\s+in\s+.+)?$",
                      text, flags=re.IGNORECASE)
    if hiring:
        return hiring.group("title").strip(), _company_or_none(hiring.group("company"))

    at = re.match(r"^(?P<title>.+?)\s+at\s+(?P<company>[^|–—-]+)$", text, flags=re.IGNORECASE)
    if at:
        return at.group("title").strip(), _company_or_none(at.group("company"))

    parts = re.split(r"\s+[|–—]\s+|\s+-\s+", text, maxsplit=1)
    if len(parts) < 2:
        return text.strip(), None
    company = re.sub(r"\s+(careers|jobs)$", "", parts[1].strip(), flags=re.IGNORECASE)
    company = re.split(r"\s+[|–—]\s+|\s+-\s+", company)[0]
    return parts[0].strip(), _company_or_none(company)


def _company_or_none(name: str | None) -> str | None:
    cleaned = (name or "").strip(" .|-")
    if not cleaned or cleaned.lower() in JOB_BOARD_NAMES:
        return None
    return cleaned
