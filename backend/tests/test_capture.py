from datetime import UTC, datetime
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import httpx
from sqlalchemy import select

from support import ApiHarness
from ingest.sync import merge_posting
from models.company_model import Company
from models.job_model import Job
from models.job_source_model import JobSource
from services.capture_service import resolve_url


FIXTURES = Path(__file__).parent / "fixtures" / "capture"


class CaptureTests(TestCase):
    def test_greenhouse_url_resolves_to_api(self):
        def respond(request):
            self.assertEqual(request.url.host, "boards-api.greenhouse.io")
            self.assertEqual(request.url.path, "/v1/boards/example/jobs/5678")
            return httpx.Response(200, json={
                "id": 5678, "title": "Backend Intern", "company_name": "Example",
                "location": {"name": "Pune"}, "absolute_url": "https://boards.greenhouse.io/example/jobs/5678",
                "content": "<p>Build Python APIs.</p>",
            })
        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            posting = resolve_url((FIXTURES / "greenhouse_url.txt").read_text().strip(), client)
        self.assertEqual((posting["title"], posting["provider_job_id"], posting["company"]), ("Backend Intern", "5678", "Example"))

    def test_jsonld_parsed(self):
        def respond(request):
            self.assertEqual(request.headers["Host"], "example.com")
            self.assertEqual(request.extensions["sni_hostname"], "example.com")
            return httpx.Response(200, text=(FIXTURES / "jsonld_jobposting.html").read_text(),
                                  headers={"Content-Type": "text/html"})
        with patch("services.capture_service._public_address", return_value="1.1.1.1"):
            with httpx.Client(transport=httpx.MockTransport(respond)) as client:
                posting = resolve_url("https://example.com/jobs/123", client)
        self.assertEqual(posting["title"], "Backend Intern")
        self.assertEqual(posting["company"], "Example")
        self.assertEqual(posting["location"], "Pune, India")
        self.assertEqual(posting["posted_at"], "2026-12-10")

    def test_private_ip_blocked(self):
        def no_request(_request):
            self.fail("Private addresses must be blocked before an HTTP request")
        with httpx.Client(transport=httpx.MockTransport(no_request)) as client:
            for url in ("http://127.0.0.1", "http://10.0.0.5", "http://169.254.169.254"):
                self.assertEqual(resolve_url(url, client), {"reason": "blocked"})

    def test_text_fallback_stays_private(self):
        h = ApiHarness()
        self.addCleanup(h.close)
        h.login_as(h.make_user("manual-capture@example.test"))
        with patch("routers.job_router.resolve_url", return_value={"reason": "unsupported"}):
            result = h.client.post("/jobs/capture", json={
                "url": "https://example.com/jobs/one", "title": "Backend Intern", "company": "Example",
                "page_text": "Develop API integrations.",
            })
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["source"], "capture_text")
        h.login_as(h.make_user("other-capture@example.test"))
        self.assertEqual(h.client.get(f"/jobs/{result.json()['id']}").status_code, 404)

    def test_unknown_board_added_inactive(self):
        h = ApiHarness()
        self.addCleanup(h.close)
        h.login_as(h.make_user("capture@example.test"))
        data = {"title": "Backend Intern", "company": "Example", "location": "Pune", "description": "Build APIs",
                "url": "https://boards.greenhouse.io/example/jobs/5678", "provider": "greenhouse",
                "provider_job_id": "5678", "board_slug": "example"}
        with patch("routers.job_router.resolve_url", return_value=data):
            response = h.client.post("/jobs/capture", json={"url": data["url"]})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["user_state"], "saved")
        self.assertFalse(h.db.scalars(select(Company)).one().active)

    def test_capture_dedupes_with_index(self):
        h = ApiHarness()
        self.addCleanup(h.close)
        h.login_as(h.make_user("index-capture@example.test"))
        company = Company(name="Example", provider="greenhouse", board_slug="example", active=True)
        h.db.add(company)
        h.db.flush()
        posting = {"title": "Backend Intern", "location": "Pune", "description": "Build APIs", "provider_job_id": "5678",
                   "url": "https://boards.greenhouse.io/example/jobs/5678"}
        job, _, _ = merge_posting(h.db, posting, company=company.name, source=company.provider, now=datetime.now(UTC), board=company)
        h.db.commit()
        with patch("routers.job_router.resolve_url", return_value={**posting, "company": "Example"}):
            response = h.client.post("/jobs/capture", json={"url": posting["url"]})
        self.assertEqual(response.json()["id"], job.id)
        self.assertEqual(len(h.db.scalars(select(Job)).all()), 1)
        self.assertCountEqual(h.db.scalars(select(JobSource.source)).all(), ["capture", "greenhouse"])
