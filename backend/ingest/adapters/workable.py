import httpx

from services.html_text import html_to_text
from .http import SLUG, board_rows
from .normalize import _employment_label, _iso_date


def fetch(slug: str, client: httpx.Client) -> dict:
    if not SLUG.fullmatch(slug):
        return {"status": "not_found", "postings": []}
    url = f"https://www.workable.com/api/accounts/{slug}?details=true"
    status, rows = board_rows(client, url, "jobs")
    postings = []
    for row in rows:
        posting_id = row.get("shortcode") or row.get("code")
        title = row.get("title")
        job_url = row.get("application_url") or row.get("shortlink") or row.get("url")
        if not (posting_id and title and job_url):
            continue
        locations = list(dict.fromkeys(part for part in (row.get("city"), row.get("state"), row.get("country")) if part))
        workplace = row.get("workplace_type")
        postings.append({
            "provider_job_id": str(posting_id), "title": title, "url": job_url,
            "location": ", ".join(locations) or None,
            "description": html_to_text(row.get("description") or ""),
            "employment_type": _employment_label(row.get("employment_type")),
            "is_remote": workplace == "remote" if workplace else row.get("telecommuting"),
            "posted_timestamp": row.get("published_on"),
            "posted_at": _iso_date(row.get("published_on")),
        })
    return {"status": status, "postings": postings}
