from io import BytesIO
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
import zipfile

from support import ApiHarness, seed_owned_resources

from models.application_model import Application
from models.auth_token_model import AuthToken
from models.github_evidence_model import GitHubEvidence
from models.growth_priority_model import GrowthPriority
from models.job_model import Job
from models.match_model import MatchResult
from models.resume_model import Resume
from models.resume_version_model import ResumeVersion
from models.usage_model import UsageEvent
from models.user_job_model import UserJob
from models.user_model import User
from services import account_service


OWNED_TABLES = [Application, AuthToken, GitHubEvidence, GrowthPriority, MatchResult,
                Resume, ResumeVersion, UsageEvent, UserJob]


class AccountLifecycleTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.dir = tempfile.TemporaryDirectory()
        self.resume_dir = Path(self.dir.name)
        self.patcher = patch.object(account_service, "RESUME_DIR", self.resume_dir)
        self.patcher.start()

        self.user = self.h.make_user("asha@example.com")
        self.other = self.h.make_user("ravi@example.com")
        self.ids = seed_owned_resources(self.h, self.user)
        self.other_ids = seed_owned_resources(self.h, self.other)

        resume = self.h.db.get(Resume, self.ids["resume"])
        resume.stored_filename = f"{resume.id}.pdf"
        resume.original_filename = "Asha Resume.pdf"
        (self.resume_dir / resume.stored_filename).write_bytes(b"%PDF-asha")
        other_resume = self.h.db.get(Resume, self.other_ids["resume"])
        other_resume.stored_filename = f"{other_resume.id}.pdf"
        (self.resume_dir / other_resume.stored_filename).write_bytes(b"%PDF-ravi")
        self.h.db.add(MatchResult(id=str(uuid4()), user_id=self.user.id, resume_id=resume.id,
                                  resume_version_key=f"resume:{resume.id}",
                                  job_id=self.ids["job"], eligible=True, eligibility_status="eligible",
                                  coverage_percent=50.0))
        self.h.db.add(UsageEvent(user_id=self.user.id, provider="gemini", feature="t", units=1,
                                 input_tokens=0, output_tokens=0, status="ok"))
        self.h.db.commit()
        self.h.login_as(self.user)

    def tearDown(self):
        self.patcher.stop()
        self.dir.cleanup()
        self.h.close()

    def _export(self):
        response = self.h.client.get("/auth/me/export")
        self.assertEqual(200, response.status_code, response.text[:300])
        return response, zipfile.ZipFile(BytesIO(response.content))

    def test_export_contains_every_table_and_files(self):
        response, archive = self._export()
        self.assertEqual("application/zip", response.headers["content-type"])
        self.assertIn('filename="careerpilot-export.zip"', response.headers["content-disposition"])
        names = set(archive.namelist())
        for table in ["account", "resumes", "resume_versions", "candidate_profiles", "saved_jobs",
                      "applications", "match_results", "github_evidence", "growth_priorities", "usage_events"]:
            self.assertIn(f"{table}.json", names)
        self.assertIn("files/Asha Resume.pdf", names)
        account = json.loads(archive.read("account.json"))
        self.assertEqual("asha@example.com", account["email"])
        self.assertNotIn("hashed_password", account)
        resumes = json.loads(archive.read("resumes.json"))
        self.assertNotIn("stored_filename", resumes[0])

    def test_export_excludes_other_users_rows(self):
        _, archive = self._export()
        applications = json.loads(archive.read("applications.json"))
        self.assertEqual([self.ids["application"]], [row["id"] for row in applications])
        self.assertNotIn(b"%PDF-ravi", b"".join(archive.read(name) for name in archive.namelist()))

    def test_delete_requires_matching_email(self):
        response = self.h.client.request("DELETE", "/auth/me", json={"confirm_email": "wrong@example.com"})
        self.assertEqual(400, response.status_code)
        self.assertIsNotNone(self.h.db.get(User, self.user.id))

    def test_delete_removes_all_rows_and_files(self):
        user_id = self.user.id
        response = self.h.client.request("DELETE", "/auth/me", json={"confirm_email": "ASHA@example.com"})
        self.assertEqual(204, response.status_code)
        self.h.db.expire_all()
        self.assertIsNone(self.h.db.get(User, user_id))
        for model in OWNED_TABLES:
            self.assertEqual(0, self.h.db.query(model).filter(model.user_id == user_id).count(), model.__name__)
        self.assertIsNone(self.h.db.get(Job, self.ids["job"]), "private manual job should be deleted")
        self.assertFalse((self.resume_dir / f"{self.ids['resume']}.pdf").exists())

    def test_delete_keeps_other_users_data(self):
        self.h.client.request("DELETE", "/auth/me", json={"confirm_email": "asha@example.com"})
        self.h.db.expire_all()
        self.assertIsNotNone(self.h.db.get(User, self.other.id))
        self.assertIsNotNone(self.h.db.get(Application, self.other_ids["application"]))
        self.assertTrue((self.resume_dir / f"{self.other_ids['resume']}.pdf").exists())
