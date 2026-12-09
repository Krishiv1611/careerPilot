from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from services.ats_feed_service import normalize_ats_posting, fetch_direct_ats_jobs


class ATSFeedServiceTests(TestCase):
    def test_normalize_ats_posting_extracts_clean_job_record_lever(self):
        raw_lever = {
            "id": "lever-123",
            "text": "Junior Software Engineer",
            "categories": {"location": "Bengaluru", "commitment": "Full-time", "team": "Engineering"},
            "descriptionPlain": "We are seeking a junior backend engineer. Requirements: Python, SQL. 0-2 years experience.",
            "hostedUrl": "https://jobs.lever.co/stripe/lever-123",
        }
        job = normalize_ats_posting(raw_lever, provider="lever", company="Stripe")
        self.assertIsNotNone(job)
        self.assertEqual("Junior Software Engineer", job["title"])
        self.assertEqual("Stripe", job["company"])
        self.assertEqual("verified_ats", job["verification_status"])
        self.assertIn("Python", job["description"])
        self.assertEqual("https://jobs.lever.co/stripe/lever-123", job["job_url"])

    def test_normalize_ats_posting_extracts_clean_job_record_greenhouse(self):
        raw_gh = {
            "id": 456,
            "title": "Associate Software Engineer",
            "location": {"name": "Remote"},
            "content": "Requirements: Python, React. Entry level 0-1 years.",
            "absolute_url": "https://boards.greenhouse.io/airbnb/jobs/456",
        }
        job = normalize_ats_posting(raw_gh, provider="greenhouse", company="Airbnb")
        self.assertIsNotNone(job)
        self.assertEqual("Associate Software Engineer", job["title"])
        self.assertEqual("Airbnb", job["company"])
        self.assertEqual("verified_ats", job["verification_status"])

    def test_drops_senior_jobs_from_direct_feed(self):
        raw_gh = {
            "id": "gh-789",
            "title": "Principal Distributed Systems Architect",
            "content": "Requires 10+ years experience in high throughput systems.",
            "absolute_url": "https://boards.greenhouse.io/uber/jobs/789",
        }
        job = normalize_ats_posting(raw_gh, provider="greenhouse", company="Uber")
        self.assertIsNone(job)

    @patch("services.ats_feed_service._fetch_json_endpoint")
    def test_fetch_direct_ats_jobs_aggregates_fresher_roles(self, mock_fetch):
        mock_fetch.return_value = [
            {
                "id": "item-1",
                "text": "Software Engineering Intern",
                "categories": {"location": "San Francisco", "commitment": "Internship"},
                "descriptionPlain": "Summer 2027 SWE internship. Python and algorithms.",
                "hostedUrl": "https://jobs.lever.co/openai/item-1",
            }
        ]
        results = fetch_direct_ats_jobs(query="software", limit=5)
        self.assertTrue(len(results) > 0)
        self.assertEqual("verified_ats", results[0]["verification_status"])
        self.assertEqual("Software Engineering Intern", results[0]["title"])


import json as _json

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "ats"


def load(name):
    return _json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class FaithfulNormalizationTests(TestCase):
    def test_greenhouse_description_is_unescaped_text(self):
        job = normalize_ats_posting(load("greenhouse_job.json"), "greenhouse", "Example")
        self.assertNotIn("&lt;", job["description"])
        self.assertNotIn("<", job["description"])
        self.assertIn("payments team & ship fast.", job["description"])
        self.assertIn("\n- Python or Go\n- SQL fundamentals", job["description"])

    def test_posted_at_from_provider_not_now(self):
        self.assertEqual("2024-12-08", normalize_ats_posting(load("lever_posting.json"), "lever", "Example")["posted_at"])
        self.assertEqual("2026-11-30", normalize_ats_posting(load("greenhouse_job.json"), "greenhouse", "Example")["posted_at"])
        self.assertEqual("2026-11-28", normalize_ats_posting(load("ashby_job.json"), "ashby", "Example")["posted_at"])

    def test_missing_posted_at_is_none(self):
        raw = load("greenhouse_job.json")
        raw.pop("first_published")
        self.assertIsNone(normalize_ats_posting(raw, "greenhouse", "Example")["posted_at"])

    def test_ashby_remote_only_when_isRemote(self):
        raw = load("ashby_job.json")
        job = normalize_ats_posting(raw, "ashby", "Example")
        self.assertEqual("Bengaluru", job["location"])
        self.assertFalse(job["is_remote"])
        raw["isRemote"] = True
        job = normalize_ats_posting(raw, "ashby", "Example")
        self.assertEqual("Bengaluru · Remote", job["location"])
        self.assertTrue(job["is_remote"])

    def test_lever_remote_from_workplace_type(self):
        self.assertTrue(normalize_ats_posting(load("lever_posting.json"), "lever", "Example")["is_remote"])

    def test_missing_employment_type_is_none(self):
        self.assertIsNone(normalize_ats_posting(load("greenhouse_job.json"), "greenhouse", "Example")["employment_type"])
        self.assertIsNone(normalize_ats_posting(load("lever_posting.json"), "lever", "Example")["employment_type"])

    def test_ashby_employment_type_is_readable(self):
        self.assertEqual("Internship", normalize_ats_posting(load("ashby_job.json"), "ashby", "Example")["employment_type"])

    def test_ids_are_stable_and_provider_scoped(self):
        first = normalize_ats_posting(load("lever_posting.json"), "lever", "Example")
        second = normalize_ats_posting(load("lever_posting.json"), "lever", "Example")
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(24, len(first["id"]))
        self.assertEqual("lever", first["provider"])
        self.assertEqual("5ac21346-8e0c-4494-8e7a-3eb92ff77902", first["provider_job_id"])

    def test_experience_level_never_defaults_to_entry(self):
        self.assertIsNone(normalize_ats_posting(load("ashby_job.json"), "ashby", "Example")["experience_level"])


class HtmlToTextTests(TestCase):
    def test_blocks_become_lines(self):
        from services.html_text import html_to_text
        self.assertEqual("Intro\n- One\n- Two\nEnd", html_to_text("<p>Intro</p><ul><li>One</li><li>Two</li></ul><p>End</p>"))

    def test_scripts_dropped_and_entities_decoded(self):
        from services.html_text import html_to_text
        self.assertEqual("Tom & Jerry ₹5", html_to_text("<script>x()</script><b>Tom &amp; Jerry</b> &#8377;5"))
