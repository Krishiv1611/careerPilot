import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

import httpx
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("CAREERPILOT_ALLOW_SQLITE_FOR_TESTS", "true")

from ingest.adapters import adapters
from ingest.sync import sync_company
from models.company_model import Company
from models.database import Base
from models.job_model import Job
from models.job_source_model import JobSource


FIXTURES = Path(__file__).parent / "fixtures" / "ats"


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class IngestionFixture:
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.company = Company(name="Example", provider="greenhouse", board_slug="example", active=True)
        self.db.add(self.company)
        self.db.commit()
        self.now = datetime(2026, 12, 10, 8, tzinfo=UTC)
        self.posting = {
            "provider_job_id": "123", "title": "Software Engineer I", "location": "Pune, India",
            "description": "Build APIs.", "url": "https://job-boards.greenhouse.io/example/jobs/123",
            "posted_at": "2026-12-09", "is_remote": False,
        }
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.db.close)

    def sync(self, postings, hours=0, status="ok", company=None):
        company = company or self.company
        now = self.now + timedelta(hours=hours)
        with patch.dict(adapters, {company.provider: lambda _slug, _client: {"status": status, "postings": postings}}):
            stats = sync_company(self.db, company, None, now)
        self.db.commit()
        return stats


class IngestionTests(IngestionFixture, TestCase):
    def test_new_posting_inserted_with_first_seen(self):
        self.assertEqual(self.sync([self.posting]), {"seen": 1, "new": 1, "updated": 0, "closed": 0})
        job = self.db.scalars(select(Job)).one()
        self.assertEqual(job.first_seen_at.replace(tzinfo=UTC), self.now)
        self.assertEqual(job.posted_date.isoformat(), "2026-12-09")
        self.assertEqual(job.provider_job_id, "123")

    def test_unchanged_posting_updates_last_seen_only(self):
        self.sync([self.posting])
        self.assertEqual(self.sync([self.posting], 6)["updated"], 0)
        job = self.db.scalars(select(Job)).one()
        self.assertEqual(job.first_seen_at.replace(tzinfo=UTC), self.now)
        self.assertEqual(job.last_seen_at.replace(tzinfo=UTC), self.now + timedelta(hours=6))
        self.assertEqual(job.description, "Build APIs.")

    def test_job_closed_after_two_missed_syncs(self):
        self.sync([self.posting])
        self.assertEqual(self.sync([], 6)["closed"], 0)
        self.assertEqual(self.sync([], 12)["closed"], 1)
        self.assertIsNotNone(self.db.scalars(select(Job)).one().closed_at)

    def test_failed_sync_does_not_close_jobs(self):
        self.sync([self.posting])
        self.sync([], 6)
        self.assertEqual(self.sync([], 12, "rate_limited")["closed"], 0)
        self.assertIsNone(self.db.scalars(select(Job)).one().closed_at)
        self.assertEqual(self.company.last_status, "rate_limited")
        self.assertEqual(self.company.consecutive_failures, 1)

    def test_fingerprint_dedupe_merges_sources(self):
        alternate = Company(name="Example", provider="lever", board_slug="example", active=True)
        self.db.add(alternate)
        self.db.commit()
        self.sync([self.posting])
        self.sync([{**self.posting, "title": "Software Engineer II", "provider_job_id": "other",
                    "url": "https://jobs.lever.co/example/other"}], 1, company=alternate)
        job = self.db.scalars(select(Job)).one()
        self.assertEqual({source.source for source in self.db.scalars(select(JobSource))}, {"greenhouse", "lever"})
        self.sync([], 6)
        self.sync([], 12)
        self.assertIsNone(job.closed_at)
        self.sync([], 13, company=alternate)
        self.sync([], 19, company=alternate)
        self.assertIsNotNone(job.closed_at)

    def test_longer_description_wins(self):
        alternate = Company(name="Example", provider="lever", board_slug="example", active=True)
        self.db.add(alternate)
        self.db.commit()
        self.sync([self.posting])
        other = {**self.posting, "provider_job_id": "other", "url": "https://jobs.lever.co/example/other",
                 "description": "Build APIs for a Python platform."}
        stats = self.sync([other], 6, company=alternate)
        self.assertEqual(stats["updated"], 1)
        self.sync([{**other, "description": "Build APIs."}], 12, company=alternate)
        self.assertEqual(self.db.scalars(select(Job)).one().description, "Build APIs for a Python platform.")

    def test_ingestion_updates_facts_with_source_evidence(self):
        self.sync([self.posting])
        evidence = "This role pays ₹8 LPA."
        self.sync([{**self.posting, "description": evidence}], 6)
        salary = self.db.scalars(select(Job)).one().facts["salary"]
        self.assertEqual((salary["min"], salary["evidence"]), (800000, evidence))


class AdapterTests(TestCase):
    def test_all_supported_public_board_formats(self):
        cases = {
            "greenhouse": {"jobs": [load("greenhouse_job.json")]},
            "lever": [load("lever_posting.json")],
            "ashby": {"jobs": [load("ashby_job.json")]},
            "workable": load("workable_board.json"),
            "smartrecruiters": load("smartrecruiters_board.json"),
        }
        for provider, data in cases.items():
            with self.subTest(provider=provider):
                def respond(request):
                    if provider == "smartrecruiters" and request.url.path.endswith("/example-job"):
                        return httpx.Response(200, json={
                            "jobAd": {"sections": {"jobDescription": {"text": "<p>Build APIs.</p>"}}},
                        })
                    return httpx.Response(200, json=data)
                with httpx.Client(transport=httpx.MockTransport(respond)) as client:
                    result = adapters[provider]("example", client)
                self.assertEqual(result["status"], "ok")
                self.assertEqual(len(result["postings"]), 1)
                posting = result["postings"][0]
                self.assertTrue(posting["title"])
                self.assertTrue(posting["location"])
                self.assertTrue(posting["posted_at"])
                self.assertTrue(posting["url"].startswith("https://"))

    def test_invalid_board_response_is_not_treated_as_empty_success(self):
        with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={}))) as client:
            self.assertEqual(adapters["greenhouse"]("example", client)["status"], "error")
