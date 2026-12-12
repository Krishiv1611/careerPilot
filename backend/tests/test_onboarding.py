from unittest import TestCase

from support import ApiHarness


class OnboardingStateTests(TestCase):
    def setUp(self):
        self.harness = ApiHarness()
        self.addCleanup(self.harness.close)
        self.user = self.harness.make_user("student@example.com")
        self.harness.login_as(self.user)

    def test_new_user_starts_unonboarded_at_step_zero(self):
        body = self.harness.client.get("/auth/me").json()
        self.assertIsNone(body["onboarded_at"])
        self.assertEqual(0, body["onboarding_step"])

    def test_step_progress_is_persisted_server_side(self):
        response = self.harness.client.put("/auth/me/onboarding", json={"step": 2})
        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual(2, self.harness.client.get("/auth/me").json()["onboarding_step"])
        self.assertEqual(422, self.harness.client.put("/auth/me/onboarding", json={"step": 9}).status_code)

    def test_marking_onboarded_is_idempotent(self):
        first = self.harness.client.post("/auth/me/onboarded")
        self.assertEqual(200, first.status_code, first.text)
        stamp = first.json()["onboarded_at"]
        self.assertIsNotNone(stamp)
        self.assertEqual(stamp, self.harness.client.post("/auth/me/onboarded").json()["onboarded_at"])
        self.assertEqual(stamp, self.harness.client.get("/auth/me").json()["onboarded_at"])

    def test_onboarding_state_is_per_user(self):
        self.harness.client.post("/auth/me/onboarded")
        self.harness.client.put("/auth/me/onboarding", json={"step": 3})
        other = self.harness.make_user("other@example.com")
        self.harness.login_as(other)
        body = self.harness.client.get("/auth/me").json()
        self.assertIsNone(body["onboarded_at"])
        self.assertEqual(0, body["onboarding_step"])

    def test_unauthenticated_requests_are_rejected(self):
        self.harness.logout()
        self.assertEqual(401, self.harness.client.post("/auth/me/onboarded").status_code)
        self.assertEqual(401, self.harness.client.put("/auth/me/onboarding", json={"step": 1}).status_code)
