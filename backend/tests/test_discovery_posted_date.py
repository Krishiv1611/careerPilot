from datetime import date
from unittest import TestCase
from unittest.mock import patch

from support import ApiHarness

from models.job_model import Job


RESULT = {
    "job_search_result": {
        "jobs": [{
            "title": "SWE Intern", "company": "Example", "location": None, "employment_type": None,
            "experience_level": None, "skills": [], "description": "Python", "salary_range": None,
            "url": "https://jobs.lever.co/example/1", "source": "Lever Public ATS Feed",
            "verification_status": "verified_ats", "posted_date": "2026-11-30",
        }],
        "warnings": [],
    }
}


class DiscoveryPostedDateTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.h.login_as(self.h.make_user("asha@example.com"))

    def tearDown(self):
        self.h.close()

    def test_search_persists_provider_posted_date(self):
        with patch("routers.discovery_router.run_career_workflow", return_value=RESULT):
            response = self.h.client.post("/discovery/search", json={"query": "python intern"})
        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual(date(2026, 11, 30), self.h.db.query(Job).one().posted_date)
        self.assertEqual("2026-11-30", response.json()["jobs"][0]["posted_date"])
