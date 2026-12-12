from datetime import UTC, datetime
from unittest import TestCase
from unittest.mock import patch

from support import ApiHarness
from models.candidate_profile_model import CandidateProfile
from models.job_model import Job
from services import usage


class FeedTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.user = self.h.make_user("feed@example.test")
        self.h.login_as(self.user)
        self.h.db.add(CandidateProfile(id="profile", user_id=self.user.id, target_roles=["Backend Intern"],
                                       preferred_locations=["Pune"], graduation_year=2026))
        self.h.db.commit()

    def job(self, id, title, location="Pune", facts=None):
        now = datetime.now(UTC)
        self.h.db.add(Job(id=id, title=title, company="Example", location=location, provider="lever",
                          verification_status="verified_ats", posted_at=now, first_seen_at=now, facts=facts))
        self.h.db.commit()

    def test_feed_uses_profile_targets(self):
        self.job("match", "Backend Intern")
        self.job("wrong-role", "Security Intern")
        self.job("wrong-city", "Backend Intern", "Delhi")
        response = self.h.client.get("/feed")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["job"]["id"] for row in response.json()["items"]], ["match"])
        self.assertEqual(self.h.client.get("/jobs/match").status_code, 200)

    def test_feed_excludes_ineligible_batch(self):
        self.job("qualifies", "Backend Intern", facts={"batch_years": {"values": [2026]}})
        self.job("excluded", "Backend Intern", facts={"batch_years": {"values": [2027]}})
        response = self.h.client.get("/feed")
        rows = response.json()["items"]
        self.assertEqual([row["job"]["id"] for row in rows], ["qualifies"])
        self.assertEqual(rows[0]["eligibility"]["status"], "eligible")

    def test_widen_respects_search_quota_and_index_search_is_free(self):
        self.job("match", "Backend Intern")
        from datetime import timedelta
        refusal = usage.QuotaExceeded(usage.SEARCH, 1, datetime.now(UTC) + timedelta(minutes=30))
        with patch("routers.discovery_router.usage.reserve", side_effect=refusal) as reserve:
            free = self.h.client.post("/discovery/search", json={"query": "Backend Intern"})
            self.assertEqual(free.status_code, 200)
            self.assertEqual([row["id"] for row in free.json()["jobs"]], ["match"])
            reserve.assert_not_called()
            widened = self.h.client.post("/discovery/search?widen=true", json={"query": "Backend Intern"})
        self.assertEqual(widened.status_code, 429)
        self.assertIn("Retry-After", widened.headers)
