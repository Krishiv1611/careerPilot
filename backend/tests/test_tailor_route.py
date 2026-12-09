import os
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from support import ApiHarness

from models.job_model import Job
from models.resume_model import Resume
from models.resume_version_model import ResumeVersion
from models.user_job_model import UserJob
from services.llm_client import LLMResult


RESUME = "Asha Rao\nasha@x.com\n\nEXPERIENCE\n- Built API with Python at Acme Labs\n- Wrote tests for 12 endpoints\nEDUCATION\nB.Tech CSE"


def llm(proposals):
    return LLMResult(data={"proposals": proposals}, model="m1", input_tokens=1, output_tokens=1)


CLEAN = {"bullet_id": "s1.b1", "rewritten": "Designed and built a Python API at Acme Labs",
         "jd_requirements": ["REST APIs"], "source_bullet_ids": ["s1.b1"], "new_facts_needed": []}
INVENTED = {"bullet_id": "s1.b2", "rewritten": "Wrote tests for 12 endpoints, cutting bugs 40%",
            "jd_requirements": ["Testing"], "source_bullet_ids": ["s1.b2"],
            "new_facts_needed": ["How much did defects drop?"]}


class TailorRouteTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.user = self.h.make_user("asha@example.com")
        self.h.login_as(self.user)
        self.resume = Resume(id=str(uuid4()), user_id=self.user.id, raw_text=RESUME, file_type="pdf")
        self.job = Job(id=str(uuid4()), title="Backend Intern", company="Zeta",
                       description="Build REST APIs in Python. Write tests.")
        self.h.db.add_all([self.resume, self.job])
        self.h.db.flush()
        self.h.db.add(UserJob(id=str(uuid4()), user_id=self.user.id, job_id=self.job.id, state="saved"))
        self.h.db.commit()

    def tearDown(self):
        self.h.close()

    def _tailor(self, proposals):
        with patch("services.tailor_service.generate_json", return_value=llm(proposals)) as call:
            response = self.h.client.post(
                "/resume-studio/tailor", json={"resume_id": self.resume.id, "job_id": self.job.id}
            )
        return response, call

    def test_tailor_route_blocks_flagged_changes(self):
        response, _ = self._tailor([CLEAN, INVENTED])
        self.assertEqual(200, response.status_code, response.text)
        changes = {change["bullet_id"]: change for change in response.json()["changes"]}
        self.assertEqual("pending", changes["s1.b1"]["status"])
        self.assertEqual("blocked", changes["s1.b2"]["status"])
        self.assertIn("40", [flag["span"] for flag in changes["s1.b2"]["flags"]])
        self.assertEqual(["How much did defects drop?"], changes["s1.b2"]["questions"])

    def test_only_clean_changes_are_applied_to_draft_content(self):
        response, _ = self._tailor([CLEAN, INVENTED])
        content = response.json()["content"]
        self.assertIn("- Designed and built a Python API at Acme Labs", content)
        self.assertNotIn("40%", content)
        self.assertTrue(content.startswith("Asha Rao\nasha@x.com"))

    def test_change_metadata_and_provenance(self):
        response, call = self._tailor([CLEAN])
        body = response.json()
        change = body["changes"][0]
        self.assertEqual(["REST APIs"], change["jd_requirements"])
        self.assertEqual(["s1.b1"], change["source_bullet_ids"])
        self.assertEqual(["- Built API with Python at Acme Labs"], change["before_lines"])
        self.assertEqual("llm:m1", body["provenance"])
        self.assertIn("s1.b1", call.call_args.kwargs["parts"]["resume"])

    def test_unknown_bullet_id_is_ignored(self):
        response, _ = self._tailor([{**CLEAN, "bullet_id": "s9.b9"}])
        self.assertEqual([], response.json()["changes"])

    def test_accepting_a_blocked_change_is_refused(self):
        response, _ = self._tailor([CLEAN, INVENTED])
        version_id = response.json()["id"]
        decisions = [{"change_id": change["id"], "status": "accepted"} for change in response.json()["changes"]]
        review = self.h.client.post(f"/resume-studio/versions/{version_id}/review", json={"decisions": decisions})
        self.assertEqual(400, review.status_code)

    def test_tailor_route_503_without_key(self):
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "", "GEMINI_MODEL": ""}):
            response = self.h.client.post(
                "/resume-studio/tailor", json={"resume_id": self.resume.id, "job_id": self.job.id}
            )
        self.assertEqual(503, response.status_code)
        self.assertEqual(0, self.h.db.query(ResumeVersion).count())

    def test_other_users_resume_is_404(self):
        other = self.h.make_user("ravi@example.com")
        self.h.login_as(other)
        response, _ = self._tailor([CLEAN])
        self.assertEqual(404, response.status_code)
