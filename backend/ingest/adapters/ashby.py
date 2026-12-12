import httpx

from .http import SLUG, board_rows
from .normalize import normalize_ats_posting


def fetch(slug: str, client: httpx.Client) -> dict:
    if not SLUG.fullmatch(slug):
        return {"status": "not_found", "postings": []}
    url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"
    status, rows = board_rows(client, url, "jobs")
    postings = []
    for row in rows:
        if row.get("isListed") is False:
            continue
        job = normalize_ats_posting(row, "ashby", slug, early_career_only=False)
        if job:
            job.update(posted_timestamp=row.get("publishedAt"), compensation=row.get("compensation"))
            postings.append(job)
    return {"status": status, "postings": postings}
