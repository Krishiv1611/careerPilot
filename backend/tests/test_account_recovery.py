from datetime import datetime, timedelta, timezone
import hashlib
import re
from unittest import TestCase
from unittest.mock import patch

from support import ApiHarness

from config import Settings
from models.auth_token_model import AuthToken
from models.user_model import User
from services import email_service


PASSWORD = "correct-horse-1"


def token_from(message) -> str:
    return re.search(r"token=([A-Za-z0-9_-]+)", message["text"]).group(1)


class AccountRecoveryTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        email_service.outbox.clear()
        self.h.client.post("/auth/signup", json={"email": "Asha@Example.com", "password": PASSWORD})

    def tearDown(self):
        self.h.close()

    def _forgot(self, email="asha@example.com"):
        return self.h.client.post("/auth/password/forgot", json={"email": email})

    def _reset(self, token, password="brand-new-pass-2"):
        return self.h.client.post("/auth/password/reset", json={"token": token, "new_password": password})

    def _login(self, password=PASSWORD):
        return self.h.client.post("/auth/login", data={"username": "asha@example.com", "password": password})

    def test_signup_lowercases_email(self):
        self.assertEqual("asha@example.com", self.h.db.query(User).one().email)

    def test_login_is_case_insensitive(self):
        response = self.h.client.post("/auth/login", data={"username": "ASHA@example.com", "password": PASSWORD})
        self.assertEqual(200, response.status_code)

    def test_forgot_returns_202_for_unknown_email(self):
        response = self._forgot("nobody@example.com")
        self.assertEqual(202, response.status_code)
        self.assertEqual([], email_service.outbox)

    def test_forgot_sends_reset_link(self):
        self.assertEqual(202, self._forgot().status_code)
        self.assertEqual(1, len(email_service.outbox))
        self.assertIn("/reset-password?token=", email_service.outbox[0]["text"])

    def test_forgot_response_is_independent_of_email_transport_failure(self):
        with patch.object(email_service, "send", side_effect=email_service.EmailSendFailed("timeout")):
            known = self._forgot()
            unknown = self._forgot("nobody@example.com")

        self.assertEqual(202, known.status_code)
        self.assertEqual(known.json(), unknown.json())

    def test_only_hash_is_stored(self):
        self._forgot()
        token = token_from(email_service.outbox[0])
        row = self.h.db.query(AuthToken).one()
        self.assertNotEqual(token, row.token_hash)
        self.assertEqual(hashlib.sha256(token.encode()).hexdigest(), row.token_hash)

    def test_reset_changes_password(self):
        self._forgot()
        self.assertEqual(204, self._reset(token_from(email_service.outbox[0])).status_code)
        self.assertEqual(401, self._login().status_code)
        self.assertEqual(200, self._login("brand-new-pass-2").status_code)

    def test_reset_token_single_use(self):
        self._forgot()
        token = token_from(email_service.outbox[0])
        self.assertEqual(204, self._reset(token).status_code)
        self.assertEqual(400, self._reset(token, "another-pass-33").status_code)

    def test_reset_token_expires_after_30_minutes(self):
        self._forgot()
        token = token_from(email_service.outbox[0])
        row = self.h.db.query(AuthToken).one()
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        self.h.db.commit()
        self.assertEqual(400, self._reset(token).status_code)

    def test_reset_rejects_weak_password(self):
        self._forgot()
        self.assertEqual(422, self._reset(token_from(email_service.outbox[0]), "short").status_code)

    def test_reset_bumps_token_version(self):
        self._forgot()
        self._reset(token_from(email_service.outbox[0]))
        self.assertEqual(1, self.h.db.query(User).one().token_version)

    def test_reset_invalidates_existing_sessions(self):
        self._login()
        self._forgot()
        self._reset(token_from(email_service.outbox[0]))
        self.assertEqual(401, self.h.client.get("/auth/me").status_code)

    def test_verify_sets_timestamp(self):
        user = self.h.db.query(User).one()
        self.h.login_as(user)
        self.assertEqual(202, self.h.client.post("/auth/verify/send").status_code)
        token = token_from(email_service.outbox[-1])
        self.assertIn("/verify-email?token=", email_service.outbox[-1]["text"])
        self.assertEqual(204, self.h.client.post("/auth/verify", json={"token": token}).status_code)
        self.h.db.refresh(user)
        self.assertIsNotNone(user.email_verified_at)

    def test_reset_token_cannot_verify_email(self):
        self._forgot()
        token = token_from(email_service.outbox[0])
        self.assertEqual(400, self.h.client.post("/auth/verify", json={"token": token}).status_code)


class EmailTransportTests(TestCase):
    def test_production_without_provider_raises(self):
        settings = Settings(environment="development", resend_api_key=None)
        settings.environment = "production"
        with self.assertRaises(email_service.EmailNotConfigured):
            email_service.send("a@example.com", "Hi", "Body", settings=settings)

    def test_production_settings_require_email_provider(self):
        with self.assertRaises(Exception):
            Settings(environment="production", database_url="postgresql://x", secret_key="k" * 40,
                     frontend_url="https://app.careerpilot.in", cookie_secure=True)
