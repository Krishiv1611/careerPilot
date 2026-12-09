from datetime import datetime, timezone
import hashlib
import json
import urllib.request
import urllib.error

from services.html_text import html_to_text
from services.job_discovery_service import is_fresher_job, _is_spam_training_program


CURATED_PUBLIC_ATS_COMPANIES = [
    {"provider": "lever", "company": "Stripe", "board": "stripe"},
    {"provider": "lever", "company": "Figma", "board": "figma"},
    {"provider": "lever", "company": "Postman", "board": "postman"},
    {"provider": "lever", "company": "Cloudflare", "board": "cloudflare"},
    {"provider": "greenhouse", "company": "Airbnb", "board": "airbnb"},
    {"provider": "greenhouse", "company": "GitLab", "board": "gitlab"},
    {"provider": "greenhouse", "company": "Reddit", "board": "reddit"},
    {"provider": "greenhouse", "company": "Canonical", "board": "canonical"},
    {"provider": "ashby", "company": "Ramp", "board": "ramp"},
    {"provider": "ashby", "company": "Linear", "board": "linear"},
]


def _fetch_json_endpoint(url: str):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "CareerPilot-DirectJobSync/1.0", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as response:
            return json.loads(response.read().decode())
    except Exception:
        return None


EMPLOYMENT_TYPE_LABELS = {
    "fulltime": "Full-time",
    "full-time": "Full-time",
    "full time": "Full-time",
    "parttime": "Part-time",
    "part-time": "Part-time",
    "intern": "Internship",
    "internship": "Internship",
    "contract": "Contract",
    "temporary": "Temporary",
}


def _employment_label(value):
    if not value:
        return None
    return EMPLOYMENT_TYPE_LABELS.get(str(value).strip().lower(), str(value).strip())


def _iso_date(value):
    """Provider timestamp (ISO string or epoch milliseconds) -> 'YYYY-MM-DD' in UTC, or None."""
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)):
            moment = datetime.fromtimestamp(value / 1000, tz=timezone.utc)
        else:
            moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            if moment.tzinfo is not None:
                moment = moment.astimezone(timezone.utc)
        return moment.date().isoformat()
    except (ValueError, OverflowError, OSError):
        return None


def stable_job_id(provider: str, company: str, provider_job_id: str) -> str:
    return hashlib.sha1(f"{provider}:{company.lower()}:{provider_job_id}".encode()).hexdigest()[:24]


def normalize_ats_posting(raw_posting: dict, provider: str, company: str) -> dict | None:
    """Normalize a Lever, Greenhouse, or Ashby posting without inventing any field.

    Fields the provider doesn't state are None. Applies the fresher and
    anti-spam gates.
    """
    if not isinstance(raw_posting, dict):
        return None

    is_remote = None
    if provider == "lever":
        posting_id = str(raw_posting.get("id") or "")
        title = raw_posting.get("text") or ""
        job_url = raw_posting.get("hostedUrl") or raw_posting.get("applyUrl") or ""
        categories = raw_posting.get("categories") or {}
        location = categories.get("location") or None
        employment_type = _employment_label(categories.get("commitment"))
        workplace = (raw_posting.get("workplaceType") or "").lower()
        is_remote = True if workplace == "remote" else (False if workplace in {"on-site", "onsite", "hybrid"} else None)
        description = raw_posting.get("descriptionPlain") or html_to_text(raw_posting.get("description") or "")
        posted_at = _iso_date(raw_posting.get("createdAt"))

    elif provider == "greenhouse":
        posting_id = str(raw_posting.get("id") or "")
        title = raw_posting.get("title") or ""
        job_url = raw_posting.get("absolute_url") or ""
        location_obj = raw_posting.get("location")
        location = location_obj.get("name") if isinstance(location_obj, dict) else None
        employment_type = None
        description = html_to_text(raw_posting.get("content") or "")
        posted_at = _iso_date(raw_posting.get("first_published"))

    elif provider == "ashby":
        posting_id = str(raw_posting.get("id") or "")
        title = raw_posting.get("title") or ""
        job_url = raw_posting.get("jobUrl") or ""
        is_remote = bool(raw_posting.get("isRemote")) if "isRemote" in raw_posting else None
        location = raw_posting.get("location") or None
        if is_remote:
            location = f"{location} · Remote" if location else "Remote"
        employment_type = _employment_label(raw_posting.get("employmentType"))
        description = raw_posting.get("descriptionPlain") or html_to_text(raw_posting.get("descriptionHtml") or "")
        posted_at = _iso_date(raw_posting.get("publishedAt"))

    else:
        return None

    if not title or not job_url or not posting_id:
        return None
    if not is_fresher_job(title, description):
        return None
    if _is_spam_training_program(title, description):
        return None

    return {
        "id": stable_job_id(provider, company, posting_id),
        "provider": provider,
        "provider_job_id": posting_id,
        "title": title.strip(),
        "company": company.strip(),
        "location": location.strip() if location else None,
        "is_remote": is_remote,
        "job_url": job_url.strip(),
        "url": job_url.strip(),
        "description": description.strip(),
        "verification_status": "verified_ats",
        "posted_at": posted_at,
        "employment_type": employment_type,
        "experience_level": None,
        "source": f"{provider.capitalize()} Public ATS Feed",
    }


def fetch_direct_ats_jobs(query: str = "", limit: int = 15) -> list[dict]:
    """Fetch and aggregate verified fresher job listings directly from public company ATS endpoints."""
    results = []
    keywords = [k.lower() for k in query.split() if len(k) > 2] if query else []

    for entry in CURATED_PUBLIC_ATS_COMPANIES:
        if len(results) >= limit:
            break

        provider = entry["provider"]
        company = entry["company"]
        board = entry["board"]

        if provider == "lever":
            url = f"https://api.lever.co/v0/postings/{board}?mode=json"
            data = _fetch_json_endpoint(url)
            items = data if isinstance(data, list) else []

        elif provider == "greenhouse":
            url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
            data = _fetch_json_endpoint(url)
            items = data.get("jobs", []) if isinstance(data, dict) else []

        elif provider == "ashby":
            url = f"https://api.ashbyhq.com/posting-api/job-board/{board}"
            data = _fetch_json_endpoint(url)
            items = data.get("jobs", []) if isinstance(data, dict) else []

        else:
            items = []

        for item in items:
            normalized = normalize_ats_posting(item, provider=provider, company=company)
            if not normalized:
                continue

            # Query keyword filter
            if keywords:
                full_text = f"{normalized['title']} {normalized['description']}".lower()
                if not any(k in full_text for k in keywords):
                    continue

            results.append(normalized)
            if len(results) >= limit:
                break

    return results
