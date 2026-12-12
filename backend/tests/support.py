"""Shared API test harness.

`ApiHarness` gives each test an isolated in-memory database and a TestClient
with `get_db` overridden. `login_as(user)` overrides `get_current_user`; when
nobody is logged in the real dependency runs (and returns 401).

`IDOR_MATRIX` lists every by-id route as (method, path template, resource
kind, json body). `seed_owned_resources` creates one row of each kind for a
user; the matrix test logs in as somebody else and expects 404 everywhere.
Every task that adds a by-id route appends it here.
"""
import os
from pathlib import Path
import sys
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

import models  # noqa: F401
from main import app
from models.application_model import Application
from models.database import Base, get_db
from models.github_evidence_model import GitHubEvidence
from models.growth_priority_model import GrowthPriority
from models.job_model import Job
from models.notification_model import Notification
from models.resume_model import Resume
from models.resume_version_model import ResumeVersion
from models.saved_search_model import SavedSearch
from models.user_job_model import UserJob
from models.user_model import User
from services.user_job_service import MANUAL_JOB_SOURCE
from utils.auth import get_current_user


class ApiHarness:
    def __init__(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()

        def override_db():
            yield self.db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides.pop(get_current_user, None)
        self.client = TestClient(app)

    def make_user(self, email: str) -> User:
        user = User(email=email, hashed_password="unused", full_name=email.split("@")[0])
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def login_as(self, user: User) -> None:
        app.dependency_overrides[get_current_user] = lambda: user

    def logout(self) -> None:
        app.dependency_overrides.pop(get_current_user, None)

    def close(self) -> None:
        app.dependency_overrides.clear()
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()


def seed_owned_resources(h: ApiHarness, owner: User) -> dict[str, str]:
    """Create one owned row of every resource kind; return kind -> id."""
    job = Job(id=str(uuid4()), title="Backend Intern", company="Owner Labs",
              description="Python FastAPI", source=MANUAL_JOB_SOURCE)
    resume = Resume(id=str(uuid4()), user_id=owner.id, raw_text="Python FastAPI", file_type="pdf")
    h.db.add_all([job, resume])
    h.db.flush()
    h.db.add(UserJob(id=str(uuid4()), user_id=owner.id, job_id=job.id, state="saved"))
    version = ResumeVersion(
        id=str(uuid4()), user_id=owner.id, resume_id=resume.id, job_id=job.id,
        job_description="Python", base_content="Python", content="Python",
        approval_status="approved",
    )
    h.db.add(version)
    h.db.flush()
    application = Application(id=str(uuid4()), user_id=owner.id, job_id=job.id,
                              resume_id=resume.id, status="Saved")
    evidence = GitHubEvidence(id=str(uuid4()), user_id=owner.id, resume_version_id=version.id,
                              repository="owner/repo", evidence={"lines": []})
    priority = GrowthPriority(id=str(uuid4()), user_id=owner.id, skill="docker",
                              next_action="Ship a container", completion_rule="Repo has Dockerfile")
    notification = Notification(id=str(uuid4()), user_id=owner.id, kind="weekly_review", title="Review",
                                body="", link="/review", dedupe_key=uuid4().hex)
    saved_search = SavedSearch(id=str(uuid4()), user_id=owner.id, query={"role": "Developer"})
    h.db.add_all([application, evidence, priority, notification, saved_search])
    h.db.commit()
    return {
        "job": job.id,
        "resume": resume.id,
        "version": version.id,
        "application": application.id,
        "evidence": evidence.id,
        "priority": priority.id,
        "notification": notification.id,
        "saved_search": saved_search.id,
    }


IDOR_MATRIX: list[tuple[str, str, str, dict | None]] = [
    ("get", "/applications/{id}", "application", None),
    ("patch", "/applications/{id}/status", "application", {"status": "Preparing"}),
    ("patch", "/applications/{id}/resume", "application", {"resume_version_id": "a-resume-version"}),
    ("patch", "/applications/{id}", "application", {"notes": "x"}),
    ("delete", "/applications/{id}", "application", None),
    ("post", "/applications/{id}/stress-test", "application", None),
    ("post", "/applications/{id}/autopsy", "application", None),
    ("get", "/applications/{id}/pack", "application", None),
    ("post", "/applications/{id}/pack", "application", {}),
    ("put", "/applications/{id}/pack", "application", {}),
    ("get", "/applications/{id}/pack/export?format=zip", "application", None),
    ("get", "/applications/{id}/events", "application", None),
    ("post", "/applications/{id}/follow-up/complete", "application", {"snooze_days": 7}),
    ("post", "/github/evidence/{id}/approve", "evidence", {"selected_skills": [], "contribution": "x", "wording": "x", "confirmed": True}),
    ("post", "/growth/priorities/{id}/complete", "priority", {"external_confirmation": True}),
    ("get", "/jobs/{id}", "job", None),
    ("get", "/matches/fit-report?job_id={id}", "job", None),
    ("get", "/matches/fit-report?resume_version_id={id}", "version", None),
    ("post", "/matches/fit-report", "job", {"job_id": "{id}"}),
    ("get", "/resume/{id}", "resume", None),
    ("delete", "/resume/{id}", "resume", None),
    ("post", "/resume-studio/versions/{id}/prompt", "version", {"instruction": "move Skills first"}),
    ("post", "/resume-studio/versions/{id}/draft", "version", {"content": "x"}),
    ("post", "/resume-studio/versions/{id}/review", "version", {"decisions": []}),
    ("get", "/resume-studio/versions/{id}/download", "version", None),
    ("post", "/notifications/{id}/read", "notification", None),
    ("delete", "/saved-searches/{id}", "saved_search", None),
]
