from pathlib import Path
import sys
from threading import Event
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

    def test_verified_postings_bypass_web_training_filter(self):
        raw = lever_item("lever-123", "Junior Software Engineer")
        raw["descriptionPlain"] += " This role maintains our registration fee processing service."
        job = normalize_ats_posting(raw, "lever", "Example")
        self.assertIsNotNone(job)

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


import httpx as _httpx


def lever_item(posting_id, title, location="Bengaluru"):
    return {"id": posting_id, "text": title, "categories": {"location": location},
            "descriptionPlain": "Python, SQL. 0-1 years experience.",
            "hostedUrl": f"https://jobs.lever.co/x/{posting_id}"}


class DirectBoardFetchTests(TestCase):
    BOARDS = [
        {"provider": "lever", "company": "Alpha", "board": "alpha"},
        {"provider": "lever", "company": "Beta", "board": "beta"},
        {"provider": "lever", "company": "Gamma", "board": "gamma"},
    ]

    def _transport(self, responses):
        def handler(request):
            board = request.url.path.rstrip("/").split("/")[-1]
            status, body = responses[board]
            return _httpx.Response(status, json=body)
        return _httpx.MockTransport(handler)

    def test_round_robin_limits_one_company(self):
        responses = {
            "alpha": (200, [lever_item(f"a{i}", "Python Developer") for i in range(10)]),
            "beta": (200, [lever_item("b1", "Python Developer")]),
            "gamma": (200, []),
        }
        result = fetch_direct_ats_jobs({"role": "python developer", "location": None}, limit=4,
                                       boards=self.BOARDS, transport=self._transport(responses))
        self.assertEqual(["Alpha", "Beta", "Alpha", "Alpha"], [job["company"] for job in result["jobs"]])

    def test_failed_board_reported_not_swallowed(self):
        responses = {"alpha": (404, {}), "beta": (200, [lever_item("b1", "Python Developer")]), "gamma": (500, {})}
        with self.assertLogs("services.ats_feed_service", level="WARNING"):
            result = fetch_direct_ats_jobs({"role": "python developer"}, boards=self.BOARDS,
                                           transport=self._transport(responses))
        self.assertEqual(["Alpha", "Gamma"], sorted(result["failed_sources"]))
        self.assertEqual(["Beta"], [job["company"] for job in result["jobs"]])

    def test_timed_out_board_does_not_delay_completed_results(self):
        release_board = Event()
        slow_board_finished = Event()
        self.addCleanup(release_board.set)

        def handler(request):
            if request.url.path.endswith("/alpha"):
                release_board.wait(timeout=2)
                slow_board_finished.set()
                return _httpx.Response(200, json=[])
            return _httpx.Response(200, json=[lever_item("b1", "Python Developer")])

        with patch("services.ats_feed_service.OVERALL_TIMEOUT_S", 0.2):
            result = fetch_direct_ats_jobs(
                {"role": "python developer"}, boards=self.BOARDS[:2],
                transport=_httpx.MockTransport(handler),
            )

        self.assertFalse(slow_board_finished.is_set())
        self.assertEqual(["Alpha"], result["failed_sources"])
        self.assertEqual(["b1"], [job["provider_job_id"] for job in result["jobs"]])

    def test_filters_by_role_title_and_location(self):
        responses = {
            "alpha": (200, [lever_item("a1", "Python Developer", "Pune"),
                            lever_item("a2", "Python Developer", "Toronto"),
                            lever_item("a3", "Product Designer", "Pune")]),
            "beta": (200, []), "gamma": (200, []),
        }
        result = fetch_direct_ats_jobs({"role": "python developer", "location": "Pune"}, boards=self.BOARDS,
                                       transport=self._transport(responses))
        self.assertEqual(["a1"], [job["provider_job_id"] for job in result["jobs"]])

    def test_ashby_secondary_locations_match_the_query(self):
        board = {"provider": "ashby", "company": "Alpha", "board": "alpha"}
        posting = load("ashby_job.json")
        posting["secondaryLocations"] = [{"location": "Pune"}]
        result = fetch_direct_ats_jobs(
            {"role": posting["title"], "location": "Pune"}, boards=[board],
            transport=self._transport({"alpha": (200, {"jobs": [posting]})}),
        )
        self.assertEqual([posting["id"]], [job["provider_job_id"] for job in result["jobs"]])

    def test_registry_has_no_known_dead_lever_boards(self):
        from services.ats_feed_service import BOARD_REGISTRY
        lever = {entry["company"] for entry in BOARD_REGISTRY if entry["provider"] == "lever"}
        self.assertFalse({"Stripe", "Figma", "Cloudflare"} & lever)
        greenhouse = {entry["company"] for entry in BOARD_REGISTRY if entry["provider"] == "greenhouse"}
        self.assertTrue({"Stripe", "Figma", "Cloudflare"} <= greenhouse)
