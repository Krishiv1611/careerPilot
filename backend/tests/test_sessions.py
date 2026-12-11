from datetime import datetime, timedelta, timezone
from unittest import TestCase

from support import ApiHarness

from jose import jwt

from models.user_model import User
from utils.auth import ALGORITHM, SECRET_KEY, create_session_token


PASSWORD = "correct-horse-1"
COOKIE = "careerpilot_session"


class SessionTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.h.client.post("/auth/signup", json={"email": "asha@example.com", "password": PASSWORD})
        self.user = self.h.db.query(User).one()

    def tearDown(self):
        self.h.close()

    def _login(self):
        response = self.h.client.post("/auth/login", data={"username": "asha@example.com", "password": PASSWORD})
        self.assertEqual(200, response.status_code)
        return response

    def _me_with(self, token):
        self.h.client.cookies.clear()
        return self.h.client.get("/auth/me", cookies={COOKIE: token})

    def test_login_cookie_lasts_seven_days(self):
        cookie = self._login().headers["set-cookie"]
        self.assertIn("Max-Age=604800", cookie)

    def test_token_carries_token_version(self):
        token = self._login().cookies[COOKIE]
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        self.assertEqual(0, payload["tv"])
        self.assertEqual(self.user.session_subject, payload["sub"])

    def test_expired_token_returns_401(self):
        token = create_session_token(self.user, now=datetime.now(timezone.utc) - timedelta(days=8))
        self.assertEqual(401, self._me_with(token).status_code)

    def test_logout_revokes_token(self):
        token = self._login().cookies[COOKIE]
        self.assertEqual(200, self._me_with(token).status_code)
        self.h.client.post("/auth/logout", cookies={COOKIE: token})
        self.assertEqual(401, self._me_with(token).status_code)

    def test_deleted_account_session_stays_revoked_after_signup(self):
        token = self._login().cookies[COOKIE]
        response = self.h.client.request("DELETE", "/auth/me", json={"confirm_email": self.user.email})
        self.assertEqual(204, response.status_code)
        response = self.h.client.post("/auth/signup", json={"email": "asha@example.com", "password": PASSWORD})
        self.assertEqual(200, response.status_code)

        self.assertEqual(401, self._me_with(token).status_code)
        self.assertEqual(200, self._login().status_code)

    def test_token_version_mismatch_returns_401(self):
        token = create_session_token(self.user)
        self.user.token_version = 3
        self.h.db.commit()
        self.assertEqual(401, self._me_with(token).status_code)

    def test_me_refreshes_cookie_near_expiry(self):
        token = create_session_token(self.user, now=datetime.now(timezone.utc) - timedelta(days=6, hours=12))
        response = self._me_with(token)
        self.assertEqual(200, response.status_code)
        self.assertIn(COOKIE, response.headers.get("set-cookie", ""))

    def test_me_does_not_refresh_fresh_token(self):
        response = self._me_with(create_session_token(self.user))
        self.assertNotIn(COOKIE, response.headers.get("set-cookie", ""))

    def test_logout_without_session_is_ok(self):
        self.h.client.cookies.clear()
        self.assertEqual(200, self.h.client.post("/auth/logout").status_code)
