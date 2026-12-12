from datetime import datetime, timezone
import hashlib
from urllib.parse import urlsplit

from services.html_text import html_to_text
from services.job_discovery_service import is_fresher_job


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


def normalize_ats_posting(raw_posting: dict, provider: str, company: str, *, early_career_only: bool = True) -> dict | None:
    """Normalize a Lever, Greenhouse, or Ashby posting without inventing any field.

    Fields the provider doesn't state are None. Applies the fresher gate.
    """
    if not isinstance(raw_posting, dict):
        return None

    is_remote = None
    additional_locations = []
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
        additional_locations = [office.get("name") for office in raw_posting.get("offices") or []
                                if isinstance(office, dict)]
        employment_type = None
        description = html_to_text(raw_posting.get("content") or "")
        posted_at = _iso_date(raw_posting.get("first_published"))

    elif provider == "ashby":
        title = raw_posting.get("title") or ""
        job_url = raw_posting.get("jobUrl") or ""
        posting_id = str(raw_posting.get("id") or urlsplit(job_url).path.rstrip("/").split("/")[-1])
        is_remote = bool(raw_posting.get("isRemote")) if "isRemote" in raw_posting else None
        location = raw_posting.get("location") or None
        additional_locations = [place.get("location") for place in raw_posting.get("secondaryLocations") or []
                                if isinstance(place, dict)]
        if is_remote:
            location = f"{location} · Remote" if location else "Remote"
        employment_type = _employment_label(raw_posting.get("employmentType"))
        description = raw_posting.get("descriptionPlain") or html_to_text(raw_posting.get("descriptionHtml") or "")
        posted_at = _iso_date(raw_posting.get("publishedAt"))

    else:
        return None

    if not title or not job_url or not posting_id:
        return None
    if early_career_only and not is_fresher_job(title, description):
        return None

    return {
        "id": stable_job_id(provider, company, posting_id),
        "provider": provider,
        "provider_job_id": posting_id,
        "title": title.strip(),
        "company": company.strip(),
        "location": location.strip() if location else None,
        "additional_locations": list(dict.fromkeys(place.strip() for place in additional_locations
                                                   if isinstance(place, str) and place.strip())),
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
