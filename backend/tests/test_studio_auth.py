from unittest import TestCase

from support import ApiHarness


class StudioAuthTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()

    def tearDown(self):
        self.h.close()

    def test_application_pack_requires_auth(self):
        response = self.h.client.post(
            "/resume-studio/application-pack",
            json={"resume_text": "x", "job_description": "y"},
        )
        self.assertEqual(401, response.status_code)

    def test_cut_endpoints_are_gone(self):
        self.h.login_as(self.h.make_user("a@example.com"))
        for path in [
            "/resume-studio/score-live",
            "/resume-studio/enhance-bullet",
            "/resume-studio/export-pdf-direct",
            "/resume-studio/recruiter-xray",
        ]:
            with self.subTest(path=path):
                self.assertEqual(404, self.h.client.post(path, json={}).status_code)

    def test_text_limits_enforced(self):
        self.h.login_as(self.h.make_user("a@example.com"))
        response = self.h.client.post(
            "/resume-studio/application-pack",
            json={"resume_text": "a" * 50_001, "job_description": "y"},
        )
        self.assertEqual(422, response.status_code)

    def test_instruction_limit_enforced(self):
        self.h.login_as(self.h.make_user("a@example.com"))
        response = self.h.client.post(
            "/resume-studio/versions/missing/prompt", json={"instruction": "a" * 2_001}
        )
        self.assertEqual(422, response.status_code)
