from unittest import TestCase

from support import ApiHarness


class OutreachRouterTests(TestCase):
    def test_outreach_without_candidate_name_returns_200(self):
        harness = ApiHarness()
        self.addCleanup(harness.close)
        user = harness.make_user("asha@example.test")
        harness.login_as(user)

        for full_name, expected in (("Asha Rao", "Asha Rao"), (None, "asha")):
            user.full_name = full_name
            harness.db.commit()
            result = harness.client.post("/outreach/generate", json={"job_title": "Developer", "company_name": "Example"})
            self.assertEqual(200, result.status_code, result.text)
            self.assertTrue(result.json()["cold_email"]["body"].endswith(expected))
