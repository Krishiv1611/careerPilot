from datetime import UTC, datetime, timedelta
from unittest import TestCase

from sqlalchemy import select

from test_ingest_sync import IngestionFixture
from ingest.signals import compute_signals
from models.job_model import Job


class FreshnessTests(IngestionFixture, TestCase):
    def test_repost_counted_by_fingerprint(self):
        self.company.first_synced_at = self.now - timedelta(days=20)
        self.db.commit()
        self.sync([self.posting])
        self.sync([], 6)
        self.sync([], 12)
        self.sync([{**self.posting, "provider_job_id": "repost", "title": "Software Engineer III",
                    "url": "https://job-boards.greenhouse.io/example/jobs/repost"}], 18)
        job = self.db.scalars(select(Job)).one()
        self.assertEqual(compute_signals(self.db, job, self.now + timedelta(hours=18))["repost_count_90d"], 1)
        self.assertIsNone(job.closed_at)

    def test_redated_when_updated_without_content_change(self):
        self.sync([{**self.posting, "updated_timestamp": "2026-12-10T08:00:00Z"}])
        self.sync([{**self.posting, "updated_timestamp": "2026-12-10T14:00:00Z"}], 6)
        job = self.db.scalars(select(Job)).one()
        self.assertTrue(compute_signals(self.db, job, self.now + timedelta(hours=6))["redated"])

    def test_not_mature_hides_rates(self):
        self.sync([self.posting])
        job = self.db.scalars(select(Job)).one()
        value = compute_signals(self.db, job, datetime(2026, 12, 11, tzinfo=UTC))
        self.assertFalse(value["mature"])
        self.assertIsNone(value["company_close_rate_14d"])
        self.assertEqual(value["tracking_since"], "2026-12-10")
