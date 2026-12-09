import os
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from support import ApiHarness

from models.resume_model import Resume
from models.resume_version_model import ResumeVersion
from services.llm_client import LLMResult


RESUME = "Asha Rao\nasha@example.com\nEDUCATION\nB.Tech CSE\nPROJECTS\nBuilt a Python API with FastAPI"
NO_KEY = {"GOOGLE_API_KEY": "", "GEMINI_MODEL": ""}


class ResumeStudioPromptTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.user = self.h.make_user("asha@example.com")
        self.h.login_as(self.user)
        self.resume = Resume(id=str(uuid4()), user_id=self.user.id, raw_text=RESUME, file_type="pdf")
        self.h.db.add(self.resume)
        self.h.db.commit()

    def tearDown(self):
        self.h.close()

    def _version(self, base, content, status="draft"):
        version = ResumeVersion(
            id=str(uuid4()), user_id=self.user.id, resume_id=self.resume.id,
            job_description="Python FastAPI developer", base_content=base, content=content,
            approval_status=status,
        )
        self.h.db.add(version)
        self.h.db.commit()
        return version

    def test_prompt_without_llm_returns_503(self):
        version = self._version(RESUME, RESUME, "approved")
        with patch.dict(os.environ, NO_KEY):
            response = self.h.client.post(
                f"/resume-studio/versions/{version.id}/prompt", json={"instruction": "make it punchier"}
            )
        self.assertEqual(503, response.status_code)
        self.assertEqual("ai_unavailable", response.json()["detail"]["code"])

    def test_analyze_makes_no_content_changes(self):
        response = self.h.client.post(
            "/resume-studio/analyze",
            json={"resume_id": self.resume.id, "job_description": "Python FastAPI Docker developer"},
        )
        self.assertEqual(200, response.status_code, response.text)
        body = response.json()
        self.assertEqual([], body["content_changes"])
        self.assertEqual(RESUME, body["content"])
        self.assertEqual("rule:analysis", body["provenance"])

    def test_prompt_on_draft_diffs_against_base_not_prior_draft(self):
        draft = RESUME + "\nUnreviewed line"
        version = self._version(RESUME, draft, "draft")
        response = self.h.client.post(
            f"/resume-studio/versions/{version.id}/prompt", json={"instruction": "Move projects first"}
        )
        self.assertEqual(200, response.status_code, response.text)
        created = self.h.db.get(ResumeVersion, response.json()["id"])
        self.assertEqual(RESUME, created.base_content)
        added = [c for c in created.changes if "Unreviewed line" in c.get("after_lines", [])]
        self.assertTrue(added, "unreviewed draft line must still appear as a change to review")

    def test_deterministic_command_sets_rule_provenance(self):
        version = self._version(RESUME, RESUME, "approved")
        response = self.h.client.post(
            f"/resume-studio/versions/{version.id}/prompt", json={"instruction": "Move projects first"}
        )
        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual("rule:move-section", response.json()["provenance"])

    def test_llm_rewrite_sets_llm_provenance(self):
        version = self._version(RESUME, RESUME, "approved")
        rewritten = RESUME.replace("Built", "Designed")
        fake = LLMResult(data={"content": rewritten, "summary": "verb"}, model="m1",
                         input_tokens=1, output_tokens=1)
        with patch("services.ai_tailoring_service.generate_json", return_value=fake):
            response = self.h.client.post(
                f"/resume-studio/versions/{version.id}/prompt", json={"instruction": "Stronger verbs"}
            )
        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual("llm:m1", response.json()["provenance"])

    def test_manual_draft_has_manual_provenance(self):
        version = self._version(RESUME, RESUME, "approved")
        response = self.h.client.post(
            f"/resume-studio/versions/{version.id}/draft", json={"content": RESUME + "\nNew line"}
        )
        self.assertEqual("manual", response.json()["provenance"])
