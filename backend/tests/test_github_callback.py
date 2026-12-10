from datetime import datetime, timedelta, timezone
import os
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx
from support import ApiHarness

from models.github_connection_model import GitHubConnection
from utils.auth import COOKIE_NAME, create_session_token


class GitHubCallbackTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.user = self.h.make_user("asha@example.test")
        self.h.client.cookies.set(COOKIE_NAME, create_session_token(self.user))
        self.calls = []
        self.installations = [{"id": 100, "app_id": 42, "account": {"id": 7, "login": "asha", "type": "User"}}]
        env = patch.dict(os.environ, {
            "GITHUB_APP_ID": "42", "GITHUB_APP_SLUG": "careerpilot-test", "GITHUB_APP_PRIVATE_KEY": "unused-test-key",
            "GITHUB_CLIENT_ID": "test-github-client", "GITHUB_CLIENT_SECRET": "test-github-secret",
            "COOKIE_SECURE": "false",
        })
        env.start()
        self.addCleanup(env.stop)
        real_client = httpx.Client
        client = patch("httpx.Client", side_effect=lambda **kwargs: real_client(transport=httpx.MockTransport(self.github), **kwargs))
        client.start()
        self.addCleanup(client.stop)
        old_transport = patch("requests.get", side_effect=AssertionError("Expected the OAuth user transport."))
        old_transport.start()
        self.addCleanup(old_transport.stop)

    def github(self, request):
        self.calls.append((request.method, request.url.path))
        if request.url.path == "/login/oauth/access_token":
            self.assertEqual("github.com", request.url.host)
            self.assertEqual(["fixture-code"], parse_qs(request.content.decode())["code"])
            return httpx.Response(200, json={"access_token": "fixture-user-token"})
        if request.url.path == "/user/installations":
            self.assertEqual("Bearer fixture-user-token", request.headers["Authorization"])
            return httpx.Response(200, json={"installations": self.installations})
        if request.url.path == "/user":
            self.assertEqual("Bearer fixture-user-token", request.headers["Authorization"])
            return httpx.Response(200, json={"id": 7, "login": "asha"})
        if request.url.path == "/app/installations/100" and request.method == "DELETE":
            self.assertEqual("Bearer fixture-app-token", request.headers["Authorization"])
            return httpx.Response(204)
        self.fail(f"Unexpected GitHub API call: {request.method} {request.url.path}")

    def state(self):
        connect = self.h.client.post("/github/connect")
        self.assertEqual(200, connect.status_code, connect.text)
        return parse_qs(urlsplit(connect.json()["authorization_url"]).query)["state"][0]

    def callback(self, state, installation_id=100):
        params = {"state": state, "code": "fixture-code"}
        if installation_id is not None:
            params["installation_id"] = installation_id
        return self.h.client.get("/github/callback", params=params, follow_redirects=False)

    def test_callback_rejects_installation_not_owned_by_user(self):
        self.installations = [{"id": 100, "app_id": 42, "account": {"id": 8, "login": "other", "type": "User"}}]
        result = self.callback(self.state())
        self.assertEqual(303, result.status_code)
        self.assertIn("github=error", result.headers["location"])
        self.assertEqual(0, self.h.db.query(GitHubConnection).count())

    def test_callback_accepts_owned_installation(self):
        result = self.callback(self.state())
        self.assertEqual(303, result.status_code)
        self.assertIn("github=connected", result.headers["location"])
        connection = self.h.db.query(GitHubConnection).one()
        self.assertEqual(self.user.id, connection.user_id)
        self.assertEqual("100", connection.installation_id)
        self.assertEqual("asha", connection.account_login)
        self.assertIsNotNone(connection.oauth_verified_at)

    def test_callback_requires_state_bound_to_session(self):
        state = self.state()
        unrelated_session = create_session_token(self.user, now=datetime.now(timezone.utc) - timedelta(seconds=10))
        self.h.client.cookies.set(COOKIE_NAME, unrelated_session)
        result = self.callback(state)
        self.assertEqual(303, result.status_code)
        self.assertIn("reason=invalid_state", result.headers["location"])
        self.assertEqual([], self.calls)

    def test_callback_without_installation_id_checks_the_authorized_personal_installation(self):
        result = self.callback(self.state(), installation_id=None)
        self.assertIn("github=connected", result.headers["location"])

    def test_disconnect_uninstalls(self):
        self.assertIn("github=connected", self.callback(self.state()).headers["location"])
        with patch("services.github_mcp_service._app_headers", return_value={"Authorization": "Bearer fixture-app-token"}):
            response = self.h.client.delete("/github/connection")
        self.assertEqual(200, response.status_code, response.text)
        self.assertTrue(response.json()["uninstalled"])
        self.assertIn(("DELETE", "/app/installations/100"), self.calls)
        self.assertEqual(0, self.h.db.query(GitHubConnection).count())

    def test_legacy_binding_requires_reauthorization_before_access_or_uninstall(self):
        self.h.db.add(GitHubConnection(id=str(uuid4()), user_id=self.user.id, installation_id="100", account_login="asha"))
        self.h.db.commit()
        self.assertFalse(self.h.client.get("/github/status").json()["connected"])
        self.assertEqual(404, self.h.client.get("/github/repositories").status_code)
        self.assertFalse(self.h.client.delete("/github/connection").json()["uninstalled"])
        self.assertEqual([], self.calls)
