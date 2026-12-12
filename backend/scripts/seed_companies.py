"""Load employer boards. Verify public feed availability before enabling a board."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import httpx
from sqlalchemy import select

from config import get_settings
from ingest.adapters.http import SLUG, board_rows
from models.company_model import Company
from models.database import SessionLocal


SEED_PATH = Path(__file__).resolve().parents[1] / "data" / "companies_seed.json"
PUBLIC_BOARDS = {
    "greenhouse": ("https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", "jobs"),
    "lever": ("https://api.lever.co/v0/postings/{slug}?mode=json", None),
    "ashby": ("https://api.ashbyhq.com/posting-api/job-board/{slug}", "jobs"),
    "workable": ("https://www.workable.com/api/accounts/{slug}", "jobs"),
    "smartrecruiters": ("https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=1", "content"),
}


def _verify(entries: list[dict], provider: str) -> dict[tuple[str, str], str]:
    pattern, key = PUBLIC_BOARDS[provider]
    statuses = {}
    with httpx.Client() as client:
        for entry in entries:
            slug = entry["board_slug"]
            status, _ = board_rows(client, pattern.format(slug=slug), key)
            statuses[(provider, slug)] = status
    return statuses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Check each employer's public JSON feed.")
    parser.add_argument("--dry-run", action="store_true", help="Report results without writing to the database.")
    parser.add_argument("--seed", type=Path, default=SEED_PATH)
    args = parser.parse_args()
    entries = json.loads(args.seed.read_text(encoding="utf-8"))
    disabled = set(get_settings().disabled_providers)
    groups = {provider: [] for provider in PUBLIC_BOARDS if provider not in disabled}
    for entry in entries:
        if entry["provider"] not in PUBLIC_BOARDS or not SLUG.fullmatch(entry["board_slug"]):
            parser.error(f"Unsupported board in seed: {entry}")
        if entry["provider"] in groups:
            groups[entry["provider"]].append(entry)

    statuses = {}
    if args.verify:
        with ThreadPoolExecutor(max_workers=min(4, len(PUBLIC_BOARDS))) as pool:
            futures = [pool.submit(_verify, group, provider) for provider, group in groups.items() if group]
            for future in futures:
                statuses.update(future.result())

    if not args.dry_run:
        with SessionLocal.begin() as db:
            companies = {(row.provider, row.board_slug): row for row in db.scalars(select(Company))}
            for entry in entries:
                key = (entry["provider"], entry["board_slug"])
                board = companies.get(key)
                if board is None:
                    board = Company(**entry)
                    companies[key] = board
                    db.add(board)
                status = statuses.get(key)
                if status in {"ok", "not_found"}:
                    board.active = status == "ok"
                if status:
                    board.last_status = status
    print(f"Employer boards in seed: {len(entries)}")
    if args.verify:
        print(dict(sorted(Counter(statuses.values()).items())))


if __name__ == "__main__":
    main()
