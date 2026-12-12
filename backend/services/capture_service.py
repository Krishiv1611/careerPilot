"""Read public ATS detail and schema.org JobPosting data."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from html.parser import HTMLParser
from ipaddress import ip_address
import json
import socket
from time import monotonic
from threading import BoundedSemaphore
from urllib.parse import urlsplit

import httpx

from config import get_settings
from ingest.adapters import adapters
from ingest.adapters.http import SLUG, get_json
from ingest.adapters.normalize import _employment_label, _iso_date, normalize_ats_posting
from services.html_text import html_to_text


MAX_HTML_BYTES = 2_000_000
DEADLINE_SECONDS = 8
DNS_WORKERS = ThreadPoolExecutor(max_workers=4, thread_name_prefix="capture-dns")
DNS_SLOTS = BoundedSemaphore(4)
ATS_HOSTS = {
    "boards.greenhouse.io": ("greenhouse", "jobs"),
    "job-boards.greenhouse.io": ("greenhouse", "jobs"),
    "jobs.lever.co": ("lever", None),
    "jobs.ashbyhq.com": ("ashby", None),
    "apply.workable.com": ("workable", "j"),
}


class BlockedAddress(ValueError):
    pass


def _public_address(host, port):
    addresses = {record[4][0] for record in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    if not addresses:
        raise BlockedAddress("No address")
    for address in addresses:
        parsed = ip_address(address)
        if not parsed.is_global or parsed.is_multicast or parsed.is_reserved:
            raise BlockedAddress("Non-public address")
    return min(addresses, key=lambda address: (":" in address, address))


def _resolve_address(host, port, deadline):
    if not DNS_SLOTS.acquire(blocking=False):
        raise TimeoutError("Capture DNS slots are occupied")
    query = DNS_WORKERS.submit(_public_address, host, port)
    query.add_done_callback(lambda _result: DNS_SLOTS.release())
    return query.result(timeout=max(0, deadline - monotonic()))


def _recognized(host, path):
    definition = ATS_HOSTS.get(host)
    if definition is None:
        return None
    provider, middle = definition
    segments = path.strip("/").split("/")
    index = 2 if middle else 1
    if len(segments) <= index or (middle and segments[1] != middle):
        return None
    slug, posting_id = segments[0], segments[index]
    if SLUG.fullmatch(slug) and SLUG.fullmatch(posting_id):
        return provider, slug, posting_id
    return None


def _ats_posting(client, provider, slug, posting_id):
    if provider in get_settings().disabled_providers:
        return {"reason": "unsupported"}
    if provider in {"ashby", "workable"}:
        result = adapters[provider](slug, client)
        posting = next((entry for entry in result["postings"] if entry["provider_job_id"] == posting_id), None)
    else:
        endpoint = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs/{posting_id}" if provider == "greenhouse" else (
            f"https://api.lever.co/v0/postings/{slug}/{posting_id}?mode=json"
        )
        status, document = get_json(client, endpoint)
        if status != "ok" or not isinstance(document, dict):
            return {"reason": "not_found" if status == "not_found" else "unsupported"}
        name = document.get("company_name") or document.get("company") or slug
        posting = normalize_ats_posting(document, provider, name, early_career_only=False)
    if posting is None:
        return {"reason": "not_found"}
    return {**posting, "company": posting.get("company") or slug, "provider": provider, "board_slug": slug}


class JobPostingParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_script = False
        self.documents = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.in_script = (dict(attrs).get("type") or "").split(";")[0].strip().lower() == "application/ld+json"

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script = False

    def handle_data(self, data):
        if self.in_script:
            try:
                self.documents.append(json.loads(data))
            except (ValueError, RecursionError):
                pass


def _jobposting(document):
    nodes = [document]
    while nodes:
        node = nodes.pop()
        if isinstance(node, list):
            nodes.extend(reversed(node))
        elif isinstance(node, dict):
            types = node.get("@type")
            if types == "JobPosting" or isinstance(types, list) and "JobPosting" in types:
                yield node
            if "@graph" in node:
                nodes.append(node["@graph"])


def _locations(value):
    places = value if isinstance(value, list) else [value]
    for place in places:
        address = place.get("address") if isinstance(place, dict) else None
        if isinstance(address, dict):
            components = [part for key in ("addressLocality", "addressRegion", "addressCountry")
                          if isinstance(part := address.get(key), str) and part]
            if components:
                yield ", ".join(dict.fromkeys(components))


def _structured_posting(html, url):
    parser = JobPostingParser()
    parser.feed(html)
    for document in parser.documents:
        for post in _jobposting(document):
            employer = post.get("hiringOrganization")
            company = employer.get("name") if isinstance(employer, dict) else None
            title = post.get("title") or post.get("name")
            description = post.get("description")
            if not all(isinstance(value, str) and value.strip() for value in (company, title, description)):
                continue
            locations = list(_locations(post.get("jobLocation")))
            return {
                "title": title.strip()[:200], "company": company.strip()[:200],
                "description": html_to_text(description)[:50_000], "url": url,
                "location": locations[0][:200] if locations else None,
                "employment_type": _employment_label(post.get("employmentType")) if isinstance(post.get("employmentType"), str) else None,
                "is_remote": True if post.get("jobLocationType") == "TELECOMMUTE" else None,
                "posted_at": _iso_date(post.get("datePosted")),
            }
    return {"reason": "unsupported"}


def resolve_url(url: str, client: httpx.Client) -> dict:
    try:
        target = urlsplit(url)
        parsed = httpx.URL(url)
        host = parsed.raw_host.decode("ascii")
        port = target.port if target.port is not None else {"http": 80, "https": 443}.get(target.scheme, 0)
    except (ValueError, httpx.InvalidURL):
        return {"reason": "blocked"}
    if target.scheme not in {"http", "https"} or not host or target.username is not None or target.password is not None:
        return {"reason": "blocked"}
    if port != (443 if target.scheme == "https" else 80):
        return {"reason": "blocked"}
    known = _recognized(host, target.path)
    if known:
        return _ats_posting(client, *known)
    deadline = monotonic() + DEADLINE_SECONDS
    try:
        address = _resolve_address(host, port, deadline)
        pinned = parsed.copy_with(host=address, fragment=None)
        remaining = deadline - monotonic()
        if remaining <= 0:
            return {"reason": "unsupported"}
        user_agent = f"CareerPilot/1.0 (+{get_settings().frontend_url.rstrip('/')}/about)"
        with client.stream(
            "GET", pinned, follow_redirects=False, timeout=min(remaining, 3),
            headers={"Host": f"[{host}]" if ":" in host else host, "Connection": "close",
                     "Accept": "text/html", "Accept-Encoding": "identity", "User-Agent": user_agent},
            extensions={"sni_hostname": host},
        ) as response:
            if response.status_code == 404:
                return {"reason": "not_found"}
            if response.status_code != 200 or "html" not in response.headers.get("Content-Type", "").lower():
                return {"reason": "unsupported"}
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                return {"reason": "unsupported"}
            html = bytearray()
            for chunk in response.iter_bytes() if response.is_stream_consumed else response.iter_raw():
                if len(html) + len(chunk) > MAX_HTML_BYTES or monotonic() > deadline:
                    return {"reason": "unsupported"}
                html.extend(chunk)
            return _structured_posting(html.decode(response.encoding or "utf-8", errors="replace"), url)
    except BlockedAddress:
        return {"reason": "blocked"}
    except (OSError, httpx.HTTPError, ValueError, LookupError):
        return {"reason": "unsupported"}
