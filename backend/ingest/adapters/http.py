from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
import re
from threading import Lock
from time import monotonic, sleep
from urllib.parse import urlsplit

import httpx

from config import get_settings


SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}")
_guard = Lock()
_last_request: dict[str, float] = {}
_cooldown_until: dict[str, float] = {}


def retry_delay(value: str | None) -> float:
    if not value:
        return 0
    try:
        return max(0, float(int(value)))
    except ValueError:
        try:
            observed = parsedate_to_datetime(value)
            return max(0, (observed - datetime.now(UTC)).total_seconds())
        except (TypeError, ValueError):
            return 0


def get_json(client: httpx.Client, url: str):
    host = urlsplit(url).hostname
    while True:
        with _guard:
            now = monotonic()
            if _cooldown_until.get(host, 0) > now:
                return "rate_limited", None
            remaining = 1 - (now - _last_request.get(host, now - 1))
            if remaining <= 0:
                _last_request[host] = now
                break
        sleep(remaining)
    frontend = get_settings().frontend_url.rstrip("/")
    try:
        response = client.get(url, headers={
            "User-Agent": f"CareerPilot/1.0 (+{frontend}/about)",
            "Accept": "application/json",
        }, timeout=8, follow_redirects=False)
    except httpx.HTTPError:
        return "error", None
    delay = retry_delay(response.headers.get("Retry-After"))
    if response.status_code == 429 or delay:
        with _guard:
            _cooldown_until[host] = monotonic() + max(delay, 1)
    if response.status_code == 404:
        return "not_found", None
    if response.status_code == 429:
        return "rate_limited", None
    if response.status_code != 200:
        return "error", None
    try:
        return "ok", response.json()
    except ValueError:
        return "error", None


def board_rows(client: httpx.Client, url: str, key: str | None):
    status, document = get_json(client, url)
    if status != "ok":
        return status, []
    rows = document.get(key) if key is not None and isinstance(document, dict) else document
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        return "error", []
    return "ok", rows
