from collections import OrderedDict
from collections.abc import Callable
from threading import Lock
from time import monotonic

from services.connector_result import ConnectorResult


MAX_ENTRIES = 512
_entries: OrderedDict[str, tuple[float, ConnectorResult]] = OrderedDict()
_lock = Lock()


def get_or_fetch(key: str, ttl_s: int, fetch: Callable[[], ConnectorResult]) -> ConnectorResult:
    with _lock:
        existing = _entries.get(key)
        if existing and existing[0] > monotonic():
            _entries.move_to_end(key)
            return existing[1]
        _entries.pop(key, None)

    result = fetch()
    if result["status"] in {"ok", "not_found"}:
        with _lock:
            _entries[key] = (monotonic() + ttl_s, result)
            _entries.move_to_end(key)
            if len(_entries) > MAX_ENTRIES:
                _entries.popitem(last=False)
    return result
