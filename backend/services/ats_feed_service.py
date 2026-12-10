from datetime import datetime, timezone
import hashlib
from concurrent.futures import Future, ThreadPoolExecutor, wait
import logging
from threading import Lock

import httpx

from services.html_text import html_to_text
from services.job_discovery_service import ProviderResult, SearchQuery, is_fresher_job
from services.search_matching import location_matches, title_matches


logger = logging.getLogger(__name__)
USER_AGENT = "CareerPilot/1.0 (job discovery)"
BOARD_TIMEOUT_S = 8.0
OVERALL_TIMEOUT_S = 15.0

# Public employer job boards (provider, company, board slug). Verify with
# `python -m scripts.verify_boards` before adding entries.
BOARD_REGISTRY = [
    {"provider": "greenhouse", "company": "Stripe", "board": "stripe"},
    {"provider": "greenhouse", "company": "Figma", "board": "figma"},
    {"provider": "greenhouse", "company": "Cloudflare", "board": "cloudflare"},
    {"provider": "greenhouse", "company": "Airbnb", "board": "airbnb"},
    {"provider": "greenhouse", "company": "GitLab", "board": "gitlab"},
    {"provider": "greenhouse", "company": "Reddit", "board": "reddit"},
    {"provider": "greenhouse", "company": "Canonical", "board": "canonical"},
    {"provider": "ashby", "company": "Ramp", "board": "ramp"},
    {"provider": "ashby", "company": "Linear", "board": "linear"},
]


def board_url(provider: str, board: str) -> str:
    if provider == "lever":
        return f"https://api.lever.co/v0/postings/{board}?mode=json"
    if provider == "greenhouse":
        return f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
    if provider == "ashby":
        return f"https://api.ashbyhq.com/posting-api/job-board/{board}"
    raise ValueError(f"Unknown provider: {provider}")


def extract_items(provider: str, data) -> list:
    if provider == "lever":
        return data if isinstance(data, list) else []
    return data.get("jobs", []) if isinstance(data, dict) else []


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
        posting_id = str(raw_posting.get("id") or "")
        title = raw_posting.get("title") or ""
        job_url = raw_posting.get("jobUrl") or ""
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
    if not is_fresher_job(title, description):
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


def _fetch_board(client: httpx.Client, entry: dict) -> list | None:
    try:
        response = client.get(board_url(entry["provider"], entry["board"]), timeout=BOARD_TIMEOUT_S)
    except httpx.HTTPError as error:
        logger.warning("Job board %s/%s failed: %s", entry["provider"], entry["board"], type(error).__name__)
        return None
    if response.status_code != 200:
        logger.warning("Job board %s/%s returned HTTP %s", entry["provider"], entry["board"], response.status_code)
        return None
    try:
        return extract_items(entry["provider"], response.json())
    except ValueError:
        logger.warning("Job board %s/%s returned invalid JSON", entry["provider"], entry["board"])
        return None


def _close_after_requests(client: httpx.Client, futures: list[Future[list | None]]) -> None:
    if not futures:
        client.close()
        return

    # A running HTTP request cannot be cancelled by the executor. Let the last
    # one close the shared client so the search can return at its deadline.
    remaining = set(futures)
    lock = Lock()

    def request_finished(future: Future[list | None]) -> None:
        with lock:
            remaining.remove(future)
            last_request = not remaining
        if last_request:
            client.close()

    for future in futures:
        future.add_done_callback(request_finished)


def fetch_direct_ats_jobs(query: SearchQuery, limit: int = 30, *, boards: list[dict] | None = None,
                          transport: httpx.BaseTransport | None = None) -> ProviderResult:
    """Fetch fresher postings matching the query from employer boards, in parallel.

    Returns {"jobs": [...], "failed_sources": [company, ...]}. Results are
    interleaved across companies so one large board cannot fill the list.
    """
    role, location = query["role"], query.get("location")
    boards = boards if boards is not None else BOARD_REGISTRY
    per_company: dict[str, list[dict]] = {}
    failed: list[str] = []

    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    client = httpx.Client(transport=transport, headers=headers)
    executor = ThreadPoolExecutor(max_workers=8)
    requests: dict[Future[list | None], dict] = {}
    try:
        for entry in boards:
            requests[executor.submit(_fetch_board, client, entry)] = entry
        completed, pending = wait(requests, timeout=OVERALL_TIMEOUT_S)
    finally:
        executor.shutdown(wait=False, cancel_futures=True)
        _close_after_requests(client, [future for future in requests if not future.done()])

    if pending:
        logger.warning("Job boards timed out after %ss", OVERALL_TIMEOUT_S)
    for future, entry in requests.items():
        if future not in completed:
            failed.append(entry["company"])
            continue
        items = future.result()
        if items is None:
            failed.append(entry["company"])
            continue
        matches = []
        for item in items:
            job = normalize_ats_posting(item, provider=entry["provider"], company=entry["company"])
            if job and (not role or title_matches(role, job["title"])) and location_matches(location, job):
                matches.append(job)
        per_company[entry["company"]] = matches

    jobs: list[dict] = []
    order = [entry["company"] for entry in boards if per_company.get(entry["company"])]
    while len(jobs) < limit and any(per_company[company] for company in order):
        for company in order:
            if per_company[company] and len(jobs) < limit:
                jobs.append(per_company[company].pop(0))
    return {"jobs": jobs, "failed_sources": failed}
