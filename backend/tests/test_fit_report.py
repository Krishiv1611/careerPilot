from unittest import TestCase
from uuid import uuid4

from support import ApiHarness

from models.job_model import Job
from models.match_model import MatchResult
from models.resume_model import Resume
from models.resume_version_model import ResumeVersion
from services.user_job_service import set_user_job_state


class FitReportTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.user = self.h.make_user("fit@example.com")
        self.h.login_as(self.user)
        self.job = Job(id=str(uuid4()), title="Backend Engineer", company="Example",
                       description="Requirements: Python and SQL. Docker is nice to have.")
        self.resume = Resume(id=str(uuid4()), user_id=self.user.id, file_type="pdf",
                             raw_text="Asha Rao\nasha@example.com\nPROJECTS\n- Built a service with Python.")
        self.h.db.add_all([self.job, self.resume])
        self.h.db.flush()
        set_user_job_state(self.h.db, self.user.id, self.job.id, "saved")
        self.h.db.commit()

    def compute(self, **reference):
        return self.h.client.post("/matches/fit-report", json={"job_id": self.job.id, **reference})

    def test_upsert_not_duplicate(self):
        for _ in range(2):
            response = self.compute(resume_id=self.resume.id)
            self.assertEqual(200, response.status_code, response.text)
        self.assertEqual(1, self.h.db.query(MatchResult).count())

    def test_get_returns_latest_for_version(self):
        version = ResumeVersion(id=str(uuid4()), user_id=self.user.id, resume_id=self.resume.id,
                                job_id=self.job.id, job_description=self.job.description,
                                base_content=self.resume.raw_text, content=self.resume.raw_text + "\n- Used SQL.")
        self.h.db.add(version)
        self.h.db.commit()
        params = {"job_id": self.job.id, "resume_version_id": version.id}
        self.assertEqual(404, self.h.client.get("/matches/fit-report", params=params).status_code)
        self.assertEqual(200, self.compute(resume_id=self.resume.id).status_code)
        response = self.compute(resume_version_id=version.id)
        self.assertEqual(200, response.status_code, response.text)
        stored = self.h.client.get("/matches/fit-report", params=params)
        self.assertEqual(response.json(), stored.json())
        self.assertEqual(version.id, stored.json()["resume_ref"])
        self.assertEqual({"must_have_met": 2, "must_have_total": 2}, stored.json()["coverage"])
        self.assertEqual(2, self.h.db.query(MatchResult).count())

    def test_evidence_lines_present_for_met(self):
        response = self.compute(resume_id=self.resume.id)
        self.assertEqual(200, response.status_code, response.text)
        result = response.json()
        self.assertEqual([
            {"requirement": "python", "status": "met", "evidence": ["- Built a service with Python."]},
            {"requirement": "sql", "status": "missing", "evidence": []},
        ], result["must_haves"])
        self.assertEqual({"must_have_met": 1, "must_have_total": 2}, result["coverage"])
        self.assertEqual("rule:fit-v1", result["provenance"])

    def test_checks_are_pass_fail_list(self):
        response = self.compute(resume_id=self.resume.id)
        self.assertEqual(200, response.status_code, response.text)
        report = response.json()
        self.assertTrue(report["resume_checks"])
        for check in report["resume_checks"]:
            self.assertEqual({"id", "label", "passed", "detail"}, set(check))
            self.assertIsInstance(check["passed"], bool)
        self.assertNotIn("grade", report)
        self.assertNotIn(" pts", response.text)

    def test_no_jd_does_not_inflate(self):
        self.job.description = ""
        self.resume.raw_text += "\nSKILLS\nPython, React, Docker, Kubernetes, PostgreSQL, SQL"
        self.h.db.commit()
        fallback = self.compute(resume_id=self.resume.id)
        self.assertEqual(200, fallback.status_code, fallback.text)
        report = fallback.json()
        self.assertEqual({"must_have_met": 0, "must_have_total": 0}, report["coverage"])
        self.assertEqual([], report["preferred"])
        self.assertNotIn("required_skills", {check["id"] for check in report["resume_checks"]})

    def test_removed_endpoints_404(self):
        app = self.h.client.post("/applications", json={"job_id": self.job.id, "confirmed": True})
        self.assertEqual(200, app.status_code, app.text)
        self.assertEqual(404, self.h.client.post("/resume-studio/evidence-review", json={"resume_text": "Python"}).status_code)
        self.assertEqual(404, self.h.client.post(f"/applications/{app.json()['id']}/autopsy").status_code)

    def test_studio_uses_the_persisted_report_for_a_linked_job(self):
        result = self.h.client.post("/resume-studio/analyze", json={"job_id": self.job.id, "resume_id": self.resume.id})
        self.assertEqual(200, result.status_code, result.text)
        version = result.json()
        loaded = self.h.client.get("/matches/fit-report", params={"job_id": self.job.id, "resume_version_id": version["id"]})
        self.assertEqual(200, loaded.status_code, loaded.text)
        self.assertEqual(version["fit_report"], loaded.json())

    def test_pasted_description_can_be_previewed_after_reopening_a_version(self):
        result = self.h.client.post("/resume-studio/analyze", json={"resume_id": self.resume.id, "job_description": "Required: Python."})
        self.assertEqual(200, result.status_code, result.text)
        version = result.json()
        loaded = self.h.client.get("/matches/fit-report", params={"resume_version_id": version["id"]})
        self.assertEqual(200, loaded.status_code, loaded.text)
        self.assertEqual(version["fit_report"]["must_haves"], loaded.json()["must_haves"])
        self.assertEqual(0, self.h.db.query(MatchResult).count())
