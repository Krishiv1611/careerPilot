import httpx

from .http import SLUG, board_rows
from .normalize import normalize_ats_posting


def fetch(slug: str, client: httpx.Client) -> dict:
    if not SLUG.fullmatch(slug):
        return {"status": "not_found", "postings": []}
    status, rows = board_rows(client, f"https://api.lever.co/v0/postings/{slug}?mode=json", None)
    postings = []
    for row in rows:
        job = normalize_ats_posting(row, "lever", slug, early_career_only=False)
        if job:
            job.update(posted_timestamp=row.get("createdAt"), updated_timestamp=row.get("updatedAt"))
            postings.append(job)
    return {"status": status, "postings": postings}
