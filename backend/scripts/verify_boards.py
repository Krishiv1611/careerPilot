"""Probe every board in BOARD_REGISTRY and print its HTTP status and job count.

Read-only GETs against public job-board APIs. Not run in tests.
Usage (from backend/):  python -m scripts.verify_boards
"""
import httpx

from services.ats_feed_service import BOARD_REGISTRY, USER_AGENT, board_url, extract_items


def main(extra: list[dict] | None = None) -> list[tuple[str, str, int, int]]:
    rows = []
    with httpx.Client(timeout=10, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}) as client:
        for entry in BOARD_REGISTRY + (extra or []):
            try:
                response = client.get(board_url(entry["provider"], entry["board"]))
                count = len(extract_items(entry["provider"], response.json())) if response.status_code == 200 else 0
                status = response.status_code
            except (httpx.HTTPError, ValueError):
                status, count = 0, 0
            rows.append((entry["provider"], entry["board"], status, count))
            print(f"{entry['provider']:<11} {entry['board']:<20} {status:>4} {count:>5} jobs")
    return rows


if __name__ == "__main__":
    main()
