from concurrent.futures import Future, ThreadPoolExecutor, wait
import logging
from threading import Lock

import httpx

from ingest.adapters.normalize import normalize_ats_posting
from services.html_text import html_to_text  # noqa: F401
from services.job_discovery_service import ProviderResult, SearchQuery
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
