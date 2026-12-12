import os
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("CAREERPILOT_ALLOW_SQLITE_FOR_TESTS", "true")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import app
from models.database import Base, get_db
from models.job_model import Job
from models.user_model import User
from services.matching_service import match_resume_to_job
from utils.auth import get_current_user


class CustomJobIngestionTests(TestCase):
    def test_custom_job_text_matches_and_generates_resume_checks(self):
        resume = """John Doe
john@example.com | 555-123-4567 | github.com/johndoe

TECHNICAL SKILLS
Languages: Python, SQL
Frameworks: FastAPI

EXPERIENCE
- Engineered REST APIs using Python and FastAPI with 30% latency reduction.
"""
        jd = "Requirements: Python, FastAPI, Docker, Kubernetes. 0-2 years experience."
        result = match_resume_to_job(resume, jd, job_title="Backend Developer")

        checks = {item["id"]: item["passed"] for item in result["resume_checks"]}
        self.assertTrue(checks["email"])
        self.assertFalse(checks["required_skills"])
        self.assertIn("docker", result["missing_must_haves"])
        self.assertIn("kubernetes", result["missing_must_haves"])
        self.assertEqual("not_eligible", result["eligibility_status"])

    def test_custom_job_empty_description_handled(self):
        result = match_resume_to_job("Python developer", "")
        self.assertEqual("needs_review", result["eligibility_status"])


class CustomJobEndpointTests(TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.student = User(email="manual-job@example.com", hashed_password="unused")
        self.other_student = User(email="another-student@example.com", hashed_password="unused")
        self.db.add_all([self.student, self.other_student])
        self.db.commit()
        self.current_user = self.student

        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_current_user] = lambda: self.current_user
        self.client = TestClient(app)
        self.job_data = {
            "title": " Junior API Engineer ",
            "company": " Campus Labs ",
            "description": "Requirements: Python and FastAPI",
        }

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close()
        self.engine.dispose()

    def test_saves_user_details_without_inventing_missing_job_facts(self):
        response = self.client.post("/jobs/custom", json=self.job_data)
        self.assertEqual(200, response.status_code, response.text)
        job = response.json()
        self.assertEqual("Junior API Engineer", job["title"])
        self.assertEqual("Campus Labs", job["company"])
        self.assertEqual("user_entered", job["verification_status"])
        self.assertEqual("saved", job["user_state"])
        for field in ("url", "location", "employment_type", "experience_level"):
            self.assertIsNone(job[field])
        self.assertEqual(job, self.client.get("/jobs/saved").json()[0])

    def test_rejects_missing_facts_and_invalid_posting_url(self):
        invalid_entries = [
            {"title": " "},
            {"company": ""},
            {"description": "   "},
            {"url": "file:///sample"},
            {"url": "https://a:b@jobs.example/opening/1"},
        ]
        for entry in invalid_entries:
            with self.subTest(entry=entry):
                response = self.client.post("/jobs/custom", json={**self.job_data, **entry})
                self.assertEqual(422, response.status_code, response.text)
        self.assertEqual(0, self.db.query(Job).count())

    def test_manual_posting_stays_private_after_discovery_finds_its_public_url(self):
        url = "https://jobs.example/opportunity/1"
        response = self.client.post("/jobs/custom", json={**self.job_data, "url": url})
        self.assertEqual(200, response.status_code, response.text)
        manual_job = response.json()
        self.assertEqual(url, manual_job["url"])

        self.current_user = self.other_student
        for method, path in (("GET", ""), ("POST", "/save"), ("POST", "/dismiss")):
            response = self.client.request(method, f"/jobs/{manual_job['id']}{path}")
            self.assertEqual(404, response.status_code, response.text)
        self.assertEqual([], self.client.get("/jobs/all").json())

        provider_job = {
            "title": "Campus Labs Engineer",
            "company": "Campus Labs",
            "description": "The original public description",
            "source": "Tavily",
            "url": url,
        }
        with patch("routers.discovery_router.run_job_search") as search:
            search.return_value = {"jobs": [provider_job], "warnings": []}
            response = self.client.post("/discovery/search?widen=true", json={"query": "API engineer"})
        self.assertEqual(200, response.status_code, response.text)
        self.assertNotEqual(manual_job["id"], response.json()["jobs"][0]["id"])
        self.current_user = self.student
        self.assertEqual(manual_job, self.client.get(f"/jobs/{manual_job['id']}").json())
