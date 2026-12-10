from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Literal, TypedDict

import httpx


ConnectorStatus = Literal["ok", "not_found", "rate_limited", "upstream_error"]


class ConnectorResult(TypedDict):
    status: ConnectorStatus
    data: dict | None
    retry_after: int | None


def connector_result(status: ConnectorStatus, data: dict | None = None, retry_after: int | None = None) -> ConnectorResult:
    return {"status": status, "data": data, "retry_after": retry_after}


def classify_http_failure(response: httpx.Response, *, resource_lookup: bool = True) -> ConnectorResult:
    headers = response.headers
    if response.status_code == 429 or (
        response.status_code == 403 and ("Retry-After" in headers or headers.get("X-RateLimit-Remaining") == "0")
    ):
        return connector_result("rate_limited", retry_after=_retry_delay(headers))
    if resource_lookup and response.status_code == 404:
        return connector_result("not_found")
    return connector_result("upstream_error")


def _retry_delay(headers: httpx.Headers) -> int:
    retry_after = headers.get("Retry-After")
    now = datetime.now(timezone.utc)
    if retry_after:
        try:
            return max(1, int(retry_after))
        except ValueError:
            try:
                return max(1, int((parsedate_to_datetime(retry_after) - now).total_seconds()))
            except (ValueError, TypeError, OverflowError):
                pass
    try:
        return max(1, int(int(headers.get("X-RateLimit-Reset", "")) - now.timestamp()))
    except ValueError:
        return 60
