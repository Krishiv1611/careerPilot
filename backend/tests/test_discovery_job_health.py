import os
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import MagicMock

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("CAREERPILOT_ALLOW_SQLITE_FOR_TESTS", "true")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough")

from models.job_model import Job
from routers.discovery_router import _job_response, _save_jobs
from support import ApiHarness


class DiscoveryJobHealthTests(TestCase):
    def test_discovery_search_job_response_embeds_a_checklist_for_legacy_jobs(self):
        record = MagicMock()
        record.id = "disc-job-123"
        record.title = "Junior Backend Engineer"
        record.company = "Stripe"
        record.location = "Bengaluru"
        record.employment_type = "full-time"
        record.experience_level = "entry"
        record.skills = ["Python", "FastAPI"]
        record.description = (
            "We are seeking a junior backend engineer to join our core payments infrastructure team. "
            "You will be mentored by senior engineers and work on modern Python, FastAPI, and PostgreSQL stack. "
            "Benefits include flexible working hours and comprehensive health insurance."
        )
        record.salary_range = "12-18 LPA"
        record.url = "https://stripe.com/jobs/123"
        record.source = "lever"
        record.verification_status = "verified"
        record.fetched_at = None
        record.job_health = None

        discovery_data = {"sources": ["lever"]}
        user_state = "discovered"

        res = _job_response(record, discovery_data, user_state)
        self.assertIn("job_health", res)
        self.assertIsInstance(res["job_health"], dict)
        self.assertEqual({"checks"}, set(res["job_health"]))
        self.assertTrue(any(check["status"] == "ok" for check in res["job_health"]["checks"]))

    def test_ingest_persists_checklist_and_refreshes_it_when_the_text_changes(self):
        harness = ApiHarness()
        self.addCleanup(harness.close)
        user = harness.make_user("posting@example.com")
        posting = {"title": "Backend Engineer", "company": "Example", "source": "Greenhouse",
                   "url": "https://boards.greenhouse.io/example/jobs/1", "description": "Weekend availability is required."}
        first = _save_jobs(harness.db, [posting], user.id)[0]
        record = harness.db.get(Job, first["id"])
        self.assertEqual(first["job_health"], record.job_health)
        self.assertIn("weekend_availability", {check["id"] for check in record.job_health["checks"]})

        posting["description"] = "Our benefits include health insurance and flexible hours."
        refreshed = _save_jobs(harness.db, [posting], user.id)[0]
        self.assertEqual(first["id"], refreshed["id"])
        self.assertEqual(refreshed["job_health"], record.job_health)
        self.assertNotIn("weekend_availability", {check["id"] for check in record.job_health["checks"]})
