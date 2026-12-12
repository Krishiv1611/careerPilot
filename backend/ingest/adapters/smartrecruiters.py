import httpx

from services.html_text import html_to_text
from .http import SLUG, get_json
from .normalize import _employment_label, _iso_date


def fetch(slug: str, client: httpx.Client, *, details: bool = True) -> dict:
    if not SLUG.fullmatch(slug):
        return {"status": "not_found", "postings": []}
    url = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings"
    postings = []
    offset = 0
    while True:
        status, data = get_json(client, f"{url}?limit=100&offset={offset}")
        if status != "ok":
            return {"status": status, "postings": []}
        rows = data.get("content") if isinstance(data, dict) else None
        total = data.get("totalFound") if isinstance(data, dict) else None
        if not isinstance(rows, list) or not isinstance(total, int) or (not rows and offset < total):
            return {"status": "error", "postings": []}
        for row in rows:
            if not isinstance(row, dict):
                return {"status": "error", "postings": []}
            posting_id = str(row.get("id") or "")
            title = row.get("name")
            if not SLUG.fullmatch(posting_id) or not title:
                continue
            ad = row
            if details:
                detail_status, detail = get_json(client, f"{url}/{posting_id}")
                if detail_status not in {"ok", "not_found"}:
                    return {"status": detail_status, "postings": []}
                if detail_status == "ok" and not isinstance(detail, dict):
                    return {"status": "error", "postings": []}
                ad = {**row, **(detail or {})}
            location = ad.get("location") or {}
            sections = (ad.get("jobAd") or {}).get("sections") or {}
            description = "\n\n".join(
                html_to_text(sections[key].get("text") or "")
                for key in ("jobDescription", "qualifications", "additionalInformation")
                if key in sections
            )
            job_url = ad.get("postingUrl") or f"https://jobs.smartrecruiters.com/{slug}/{posting_id}"
            postings.append({
                "provider_job_id": posting_id, "title": title, "url": job_url,
                "location": ", ".join(location[key] for key in ("city", "country") if location.get(key)) or None,
                "description": description,
                "employment_type": _employment_label((ad.get("typeOfEmployment") or {}).get("label")),
                "is_remote": location.get("remote"),
                "posted_timestamp": ad.get("releasedDate"),
                "posted_at": _iso_date(ad.get("releasedDate")),
            })
        offset += len(rows)
        if offset >= total:
            return {"status": "ok", "postings": postings}
