from io import BytesIO
import os
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from sqlalchemy import select

from support import ApiHarness, seed_owned_resources
from models.application_model import Application
from models.resume_version_model import ResumeVersion
from models.usage_model import UsageEvent
from services.llm_client import LLMResult


class ApplicationPackTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.user = self.h.make_user("packet@example.test")
        self.h.login_as(self.user)
        self.ids = seed_owned_resources(self.h, self.user)
        self.path = f"/applications/{self.ids['application']}/pack"
        self.data = {
            "paragraphs": [{"text": "I improved revenue by 40%.", "source_bullet_ids": ["L1"]}],
            "screening": [{"answer": "I have used Python.", "source_bullet_ids": ["L1"]}],
            "outreach": {"linkedin_note": "Hello. " + "Follow up on this role. " * 25,
                         "email_subject": "Application", "email_body": "I am applying for the role."},
        }

    def link(self):
        app = self.h.db.get(Application, self.ids["application"])
        app.resume_version_id = self.ids["version"]
        self.h.db.commit()

    def generate(self):
        self.link()
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "local-test", "GEMINI_MODEL": "fake-model"}):
            with patch("services.llm_client._request_json", return_value=LLMResult(self.data, "fake-model", 12, 22)):
                return self.h.client.post(self.path, json={"screening_questions": ["What skills do you use?"]})

    def test_requires_linked_approved_version(self):
        response = self.h.client.post(self.path, json={})
        self.assertEqual(409, response.status_code)
        self.assertEqual("resume_version_required", response.json()["detail"]["code"])

    def test_invented_metric_in_letter_is_flagged(self):
        response = self.generate()
        self.assertEqual(200, response.status_code, response.text)
        self.assertIn("40%", response.json()["cover_letter"])
        self.assertTrue(any(flag["span"] == "40" and flag["kind"] == "number" for flag in response.json()["flags"]))

    def test_linkedin_note_max_299(self):
        result = self.generate().json()["outreach"]["linkedin_note"]
        self.assertLessEqual(len(result), 299)
        self.assertTrue(result.endswith("."))

    def test_pack_frozen_on_applied(self):
        initial = self.generate().json()
        self.assertEqual(200, self.h.client.patch(f"/applications/{self.ids['application']}/status", json={"status": "Applied"}).status_code)
        version = self.h.db.get(ResumeVersion, self.ids["version"])
        version.content = "Different resume"
        self.h.db.commit()
        self.assertEqual(409, self.h.client.put(self.path, json={"cover_letter": "Changed"}).status_code)
        result = self.h.client.get(self.path).json()
        self.assertIsNotNone(result["frozen_at"])
        self.assertEqual(result["cover_letter"], initial["cover_letter"])

    def test_export_zip_contents(self):
        self.assertEqual(200, self.generate().status_code)
        result = self.h.client.get(self.path + "/export?format=zip")
        self.assertEqual(200, result.status_code)
        with ZipFile(BytesIO(result.content)) as archive:
            self.assertCountEqual(archive.namelist(), ["resume.pdf", "cover-letter.pdf", "screening.txt", "outreach.txt"])
            self.assertTrue(archive.read("resume.pdf").startswith(b"%PDF"))
            self.assertIn(b"What skills do you use?", archive.read("screening.txt"))

    def test_503_without_key(self):
        self.link()
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "", "GEMINI_MODEL": ""}):
            response = self.h.client.post(self.path, json={})
        self.assertEqual(503, response.status_code)
        self.assertEqual("ai_unavailable", response.json()["detail"]["code"])
        self.assertEqual(404, self.h.client.get(self.path).status_code)

    def test_usage_recorded_for_pack(self):
        self.assertEqual(200, self.generate().status_code)
        event = self.h.db.scalars(select(UsageEvent)).one()
        self.assertEqual((event.feature, event.status, event.input_tokens, event.output_tokens), ("application_pack", "ok", 12, 22))
