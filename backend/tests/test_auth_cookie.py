import os
from unittest import TestCase
from unittest.mock import patch

from support import ApiHarness


class AuthCookieTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.h.client.post("/auth/signup", json={"email": "asha@example.com", "password": "correct-horse-1"})

    def tearDown(self):
        self.h.close()

    def _login(self):
        return self.h.client.post(
            "/auth/login", data={"username": "asha@example.com", "password": "correct-horse-1"}
        )

    def test_secure_flag_follows_settings(self):
        with patch.dict(os.environ, {"COOKIE_SECURE": "true"}):
            cookie = self._login().headers["set-cookie"]
        self.assertIn("Secure", cookie)
        self.assertIn("HttpOnly", cookie)

    def test_insecure_in_development(self):
        with patch.dict(os.environ, {"COOKIE_SECURE": "false"}):
            cookie = self._login().headers["set-cookie"]
        self.assertNotIn("Secure", cookie)
        self.assertIn("HttpOnly", cookie)
