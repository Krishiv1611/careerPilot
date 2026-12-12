import httpx

from .http import SLUG, board_rows
from .normalize import normalize_ats_posting


def fetch(slug: str, client: httpx.Client) -> dict:
    if not SLUG.fullmatch(slug):
        return {"status": "not_found", "postings": []}
    status, rows = board_rows(client, f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true", "jobs")
    postings = []
    for row in rows:
        job = normalize_ats_posting(row, "greenhouse", slug, early_career_only=False)
        if job:
            job.update(posted_timestamp=row.get("first_published"), updated_timestamp=row.get("updated_at"))
            postings.append(job)
    return {"status": status, "postings": postings}
