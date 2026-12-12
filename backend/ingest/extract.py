"""Extract stated posting facts and preserve text evidence for each one."""
import re

from services.matching_service import must_have_sections


NUMBER = r"\d[\d,]*(?:\.\d+)?"
MONEY_RANGE = rf"(?P<minimum>{NUMBER})(?:\s*(?:–|—|-|to)\s*[₹$]?\s*(?P<maximum>{NUMBER}))?"
LPA = re.compile(rf"(?:₹\s*|(?:INR|Rs\.?)\s*)?{MONEY_RANGE}\s*LPA\b", re.I)
MONEY = re.compile(rf"(?P<currency>₹|\$|INR|USD)\s*{MONEY_RANGE}", re.I)
PAY_TIME = re.compile(r"(?:/|per\s+)\s*(year|annum|month|hour)\b|\b(annual|monthly|hourly)\b", re.I)
YEARS = re.compile(r"\b(?P<min>\d{1,2})(?:\s*(?:–|—|-|to)\s*(?P<max>\d{1,2}))?\s*\+?\s*years?\b", re.I)
EXPERIENCE = re.compile(r"\bexperience\b|\byears?\s+(?:in|with|as)\b", re.I)
UNRELATED_YEARS = re.compile(r"\bfounded\b|\byears?\s+ago\b|\bcombined experience\b|\byears?\s+old\b", re.I)
BATCH = re.compile(r"\b(?:batch(?:es)?|graduat(?:e[ds]?|ing|ion)|pass[- ]?outs?)\b", re.I)
BATCH_YEAR = re.compile(r"\b20(?:2[4-9]|3[0-2])\b")
COUNTRIES = {
    "us": "United States", "u.s.": "United States", "usa": "United States",
    "united states": "United States", "uk": "United Kingdom", "united kingdom": "United Kingdom",
    "india": "India", "canada": "Canada", "australia": "Australia", "germany": "Germany",
    "singapore": "Singapore", "european union": "European Union",
}
AUTH = re.compile(
    r"\bauthori[sz]ed to work in (?:the )?(" + "|".join(map(re.escape, sorted(COUNTRIES, key=len, reverse=True))) + r")(?=[\s.,;)]|$)",
    re.I,
)
DEGREE = re.compile(
    r"\b(?P<bachelor>bachelor(?:['’]s)?(?: degree)?|b\.?tech|b\.?s\.?c\.?|b\.?e\.)\b|"
    r"\b(?P<master>master(?:['’]s)?(?: degree)?|m\.?tech|m\.?s\.?c\.?)\b|\b(?P<doctor>ph\.?d)\b",
    re.I,
)
DEGREE_NAMES = {"bachelor": "Bachelor's", "master": "Master's", "doctor": "PhD"}
BULLET = re.compile(r"^(?:[-*•]\s+|\d+[.)]\s+)")
PREFERRED = re.compile(
    r"^[ \t]*(?:preferred(?: qualifications?| skills?| experience)?|nice[- ]to[- ]have|bonus(?: points)?)[ \t]*:?[ \t]*(?:\n|(?=\S))"
    r"([\s\S]*?)(?=\n\s*(?:requirements?|qualifications?|benefits|about (?:us|the company)|responsibilities)\b|\n\s*\n\s*\n|\Z)",
    re.I | re.M,
)


def _amount(value):
    return float(str(value).replace(",", ""))


def _salary(low, high, currency, period, evidence):
    return {"min": low, "max": high, "currency": currency, "period": period, "evidence": evidence}


def _salary_from_text(lines):
    for line in lines:
        annual_india = LPA.search(line)
        if annual_india:
            low, high = annual_india.group("minimum", "maximum")
            return _salary(_amount(low) * 100000, _amount(high or low) * 100000, "INR", "year", line)
        money = MONEY.search(line)
        pay_time = PAY_TIME.search(line)
        if not money or (not pay_time and not re.search(r"\b(?:salary|compensation|pay|stipend)\b", line, re.I)):
            continue
        low, high, symbol = money.group("minimum", "maximum", "currency")
        interval = (pay_time.group(1) or pay_time.group(2)).lower() if pay_time else None
        period = {"annum": "year", "annual": "year", "monthly": "month", "hourly": "hour"}.get(interval, interval)
        currency = "USD" if symbol.strip().upper() in {"$", "USD"} else "INR"
        return _salary(_amount(low), _amount(high or low), currency, period, line)
    return None


def _provider_salary(compensation):
    if not isinstance(compensation, dict):
        return None
    candidates = [compensation, *(compensation.get("summaryComponents") or [])]
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        component = candidate.get("compensationType", candidate.get("type", "salary"))
        if str(component).lower() not in {"salary", "basesalary", "base_salary"}:
            continue
        amounts = candidate.get("compensationRange") or candidate
        low = amounts.get("min", amounts.get("minValue"))
        high = amounts.get("max", amounts.get("maxValue"))
        currency = (candidate.get("currency") or amounts.get("currencyCode") or candidate.get("currencyCode") or "").upper()
        period = str(candidate.get("period") or candidate.get("interval") or "").lower()
        period = {"annual": "year", "yearly": "year", "monthly": "month", "hourly": "hour"}.get(period, period)
        if low is not None and high is not None and len(currency) == 3 and period in {"year", "month", "hour"}:
            try:
                low, high = _amount(low), _amount(high)
            except (ValueError, TypeError):
                continue
            evidence = candidate.get("evidence") or f"{currency} {low:g}–{high:g} per {period}"
            return _salary(low, high, currency, period, evidence)
    summary = compensation.get("scrapeableCompensationSalarySummary")
    return _salary_from_text([summary]) if isinstance(summary, str) else None


def _requirement_items(blocks):
    result = {}
    for block in blocks:
        for raw in block.splitlines():
            evidence = raw.strip()
            text = BULLET.sub("", evidence).strip()
            if text:
                result.setdefault(text.casefold(), {"text": text, "evidence": evidence})
    return list(result.values())


def extract_facts(title: str, description: str, provider_comp: dict | None = None) -> dict:
    description = description or ""
    lines = [segment.strip() for segment in re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z])", description) if segment.strip()]
    facts = dict.fromkeys(("salary", "years", "batch_years", "work_auth", "degree"))
    facts["must_haves"] = _requirement_items(must_have_sections(description))
    facts["preferred"] = _requirement_items(PREFERRED.findall(description))
    facts["salary"] = _provider_salary(provider_comp) or _salary_from_text(lines)
    evidence_lines = [line for line in (title, *lines) if line]
    for line in evidence_lines:
        if facts["years"] is None and EXPERIENCE.search(line) and not UNRELATED_YEARS.search(line):
            match = YEARS.search(line)
            if match:
                low, high = match.group("min", "max")
                facts["years"] = {"min": int(low), "max": int(high) if high else None, "evidence": line}
        if facts["batch_years"] is None and BATCH.search(line):
            years = sorted({int(value) for value in BATCH_YEAR.findall(line)})
            if years:
                facts["batch_years"] = {"values": years, "evidence": line}
        if facts["work_auth"] is None:
            authorized = AUTH.search(line)
            if authorized:
                facts["work_auth"] = {"requirement": COUNTRIES[authorized.group(1).lower()], "evidence": line}
    for line in (item["evidence"] for item in facts["must_haves"]):
        degrees = list(dict.fromkeys(DEGREE_NAMES[match.lastgroup] for match in DEGREE.finditer(line)))
        if degrees:
            facts["degree"] = {"values": degrees, "evidence": line}
            break
    return facts
