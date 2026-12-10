import os
from pathlib import Path
import sys
from unittest import TestCase
from uuid import uuid4


BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("CAREERPILOT_ALLOW_SQLITE_FOR_TESTS", "true")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from main import app
from models.database import Base, get_db
from models.job_model import Job
from models.resume_model import Resume
from models.resume_version_model import ResumeVersion
from models.user_job_model import UserJob
from models.user_model import User
from services.application_service import ALLOWED_TRANSITIONS
from utils.auth import get_current_user


class ApplicationOwnershipTests(TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.Session = sessionmaker(bind=self.engine)
        Base.metadata.create_all(self.engine)
        self.db = self.Session()

        self.student = User(email="student@example.com", hashed_password="unused")
        other_student = User(email="other@example.com", hashed_password="unused")
        self.db.add_all([self.student, other_student])
        self.db.flush()

        self.job = Job(id=str(uuid4()), title="Graduate Engineer", company="Campus Labs")
        self.own_resume = Resume(
            id=str(uuid4()), user_id=self.student.id, raw_text="Python", file_type="pdf"
        )
        self.other_resume = Resume(
            id=str(uuid4()), user_id=other_student.id, raw_text="Java", file_type="pdf"
        )
        self.db.add_all([self.job, self.own_resume, self.other_resume])
        self.db.flush()
        self.db.add(UserJob(
            id=str(uuid4()), user_id=self.student.id, job_id=self.job.id, state="discovered"
        ))
        self.db.commit()

        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_current_user] = lambda: self.student
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_application_rejects_another_students_resume(self):
        response = self.client.post("/applications", json={
            "job_id": self.job.id,
            "resume_id": self.other_resume.id,
            "confirmed": True,
        })

        self.assertEqual(404, response.status_code)
        self.assertEqual("Resume not found.", response.json()["detail"])

    def test_application_accepts_the_students_own_resume_and_job(self):
        response = self.client.post("/applications", json={
            "job_id": self.job.id,
            "resume_id": self.own_resume.id,
            "confirmed": True,
        })

        self.assertEqual(200, response.status_code, response.text)
        self.db.refresh(self.db.query(UserJob).filter(UserJob.job_id == self.job.id).first())
        self.assertEqual(
            "saved",
            self.db.query(UserJob).filter(UserJob.job_id == self.job.id).first().state,
        )

        dismiss_response = self.client.post(f"/jobs/{self.job.id}/dismiss")
        self.assertEqual(409, dismiss_response.status_code)
        self.assertIn("tracked application", dismiss_response.json()["detail"])

    def _add_resume_version(self, resume, *, status="approved", job_id=None):
        version = ResumeVersion(
            id=str(uuid4()), user_id=resume.user_id, resume_id=resume.id,
            job_id=job_id, job_description="Minimum qualifications:\n- FastAPI\n- Docker",
            base_content=resume.raw_text, content="Built APIs with FastAPI.",
            approval_status=status,
        )
        self.db.add(version)
        self.db.commit()
        return version

    def _create_application(self):
        response = self.client.post("/applications", json={"job_id": self.job.id, "confirmed": True})
        self.assertEqual(200, response.status_code, response.text)
        return response.json()

    def test_response_embeds_job_summary(self):
        app = self._create_application()
        for response in (app, self.client.get("/applications/all").json()[0]):
            self.assertEqual(self.job.id, response["job"]["id"])
            self.assertEqual("Graduate Engineer", response["job"]["title"])
            self.assertEqual("Campus Labs", response["job"]["company"])

    def test_transitions_endpoint_matches_service_table(self):
        result = self.client.get("/applications/transitions")
        self.assertEqual(200, result.status_code, result.text)
        transition_data = result.json()
        self.assertEqual(list(ALLOWED_TRANSITIONS), transition_data["statuses"])
        self.assertEqual(ALLOWED_TRANSITIONS, {status: set(targets) for status, targets in transition_data["transitions"].items()})

    def test_link_unapproved_version_400(self):
        app = self._create_application()
        version = self._add_resume_version(self.own_resume, status="draft", job_id=self.job.id)
        result = self.client.patch(f"/applications/{app['id']}/resume", json={"resume_version_id": version.id})
        self.assertEqual(400, result.status_code, result.text)

    def test_link_other_users_version_404(self):
        app = self._create_application()
        version = self._add_resume_version(self.other_resume)
        result = self.client.patch(f"/applications/{app['id']}/resume", json={"resume_version_id": version.id})
        self.assertEqual(404, result.status_code, result.text)

    def test_link_approved_version_records_single_timeline_event(self):
        app = self._create_application()
        version = self._add_resume_version(self.own_resume, job_id=self.job.id)
        for _ in range(2):
            result = self.client.patch(f"/applications/{app['id']}/resume", json={"resume_version_id": version.id})
            self.assertEqual(200, result.status_code, result.text)
        updated = result.json()
        self.assertEqual(version.id, updated["resume_version_id"])
        self.assertEqual(self.own_resume.id, updated["resume_id"])
        self.assertEqual([version.id], [event["resume_version_id"] for event in updated["timeline"]
                                       if event.get("event") == "resume_linked"])

    def test_application_rejects_another_students_resume_version(self):
        version = self._add_resume_version(self.other_resume)
        response = self.client.post("/applications", json={
            "job_id": self.job.id, "resume_version_id": version.id, "confirmed": True,
        })

        self.assertEqual(404, response.status_code)

    def test_application_rejects_a_draft_resume_version(self):
        version = self._add_resume_version(self.own_resume, status="draft")
        response = self.client.post("/applications", json={
            "job_id": self.job.id, "resume_version_id": version.id, "confirmed": True,
        })

        self.assertEqual(422, response.status_code)

    def test_review_and_interview_use_the_linked_resume_and_posting_snapshot(self):
        self.job.description = "Role now requires Redis."
        version = self._add_resume_version(self.own_resume, job_id=self.job.id)
        response = self.client.post("/applications", json={
            "job_id": self.job.id, "resume_version_id": version.id, "confirmed": True,
        })
        self.assertEqual(200, response.status_code, response.text)
        application_id = response.json()["id"]

        for status in ("Applied", "Rejected"):
            updated = self.client.patch(f"/applications/{application_id}/status", json={"status": status})
            self.assertEqual(200, updated.status_code, updated.text)
        review_response = self.client.post(f"/applications/{application_id}/autopsy")
        practice_response = self.client.post(f"/applications/{application_id}/stress-test")

        self.assertEqual(200, review_response.status_code, review_response.text)
        self.assertEqual(200, practice_response.status_code, practice_response.text)
        review = review_response.json()
        practice = practice_response.json()
        self.assertEqual(["docker"], [item["skill"] for item in review["gaps"]])
        self.assertEqual("application_version", review["context"]["job_description_source"])
        self.assertEqual("application_version", review["context"]["resume_source"])
        self.assertEqual(review["context"], practice["context"])
        self.assertEqual("Built APIs with FastAPI.", practice["drill_down_questions"][0]["resume_excerpt"])
