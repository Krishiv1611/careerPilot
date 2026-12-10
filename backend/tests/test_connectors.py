from datetime import datetime, timezone
import os
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import httpx
from support import ApiHarness

from models.github_connection_model import GitHubConnection
from services.github_public_service import fetch_github_summary
from services.leetcode_service import fetch_leetcode_stats


class ConnectorApiTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.addCleanup(self.h.close)
        self.owner = self.h.make_user("owner@example.test")
        self.h.login_as(self.owner)

    def _put_github(self, result, handle=None):
        with patch("routers.connector_router.fetch_github_summary", return_value=result):
            return self.h.client.put("/connectors/github", json={"handle": handle or self._testMethodName.replace("_", "-")[:35]})

    def test_rate_limit_maps_to_429_with_retry_after(self):
        response = self._put_github({"status": "rate_limited", "data": None, "retry_after": 42})
        self.assertEqual(429, response.status_code, response.text)
        self.assertEqual("42", response.headers["Retry-After"])

    def test_404_maps_to_not_found(self):
        response = self._put_github({"status": "not_found", "data": None, "retry_after": None})
        self.assertEqual(404, response.status_code, response.text)
        self.assertIn("profile was not found", response.json()["detail"])

    def test_500_maps_to_upstream_error(self):
        response = self._put_github({"status": "upstream_error", "data": None, "retry_after": None})
        self.assertEqual(502, response.status_code, response.text)

    def test_snapshot_persisted_and_listed(self):
        response = self._put_github({"status": "ok", "data": {"public_repos": 7}, "retry_after": None}, "sample-user")
        self.assertEqual(200, response.status_code, response.text)
        account = response.json()
        self.assertEqual({"public_repos": 7}, account["last_snapshot"])
        self.assertEqual([account], self.h.client.get("/connectors").json())
        self.h.login_as(self.h.make_user("other@example.test"))
        self.assertEqual([], self.h.client.get("/connectors").json())
        self.assertEqual(404, self.h.client.post("/connectors/github/refresh").status_code)
        self.assertEqual(204, self.h.client.delete("/connectors/github").status_code)
        self.h.login_as(self.owner)
        self.assertEqual([account], self.h.client.get("/connectors").json())

    def test_unverified_handle_not_marked_verified(self):
        response = self._put_github({"status": "ok", "data": {"public_repos": 7}, "retry_after": None}, "unverified-handle")
        self.assertEqual(200, response.status_code, response.text)
        account = response.json()
        self.assertIsNone(account["verified_at"])
        self.assertNotIn("bullet_point", account["last_snapshot"])

    def test_cache_hit_avoids_second_request(self):
        result = {"status": "ok", "data": {"public_repos": 7}, "retry_after": None}
        with patch("routers.connector_router.fetch_github_summary", return_value=result) as provider:
            for handle in ("cache-profile-example", "CACHE-PROFILE-EXAMPLE"):
                response = self.h.client.put("/connectors/github", json={"handle": handle})
                self.assertEqual(200, response.status_code, response.text)
            provider.assert_called_once()

    def test_verification_follows_the_current_private_github_binding(self):
        connection = GitHubConnection(id=str(uuid4()), user_id=self.owner.id, installation_id="100",
                                      account_login="VerifiedHandle", oauth_verified_at=datetime.now(timezone.utc))
        self.h.db.add(connection)
        self.h.db.commit()
        data = {"public_repos": 10, "sample_size": 2, "top_languages": ["Python"], "total_stars": 5}
        response = self._put_github({"status": "ok", "data": data, "retry_after": None}, "verifiedhandle")
        self.assertEqual(200, response.status_code, response.text)
        self.assertIsNotNone(response.json()["verified_at"])
        self.assertIn("bullet_point", response.json()["last_snapshot"])

        self.h.db.delete(connection)
        self.h.db.commit()
        refreshed = self.h.client.post("/connectors/github/refresh")
        self.assertEqual(200, refreshed.status_code, refreshed.text)
        self.assertIsNone(refreshed.json()["verified_at"])
        self.assertNotIn("bullet_point", refreshed.json()["last_snapshot"])


class ConnectorProviderTests(TestCase):
    def test_leetcode_sends_referer(self):
        def provider(request):
            self.assertEqual("https://leetcode.com", request.headers["Referer"])
            return httpx.Response(200, json={"data": {"matchedUser": {"username": "alpha", "submitStats": {
                "acSubmissionNum": [{"difficulty": "All", "count": 9}],
            }}}})

        result = fetch_leetcode_stats("alpha", transport=httpx.MockTransport(provider))
        self.assertEqual("ok", result["status"])
        self.assertEqual(9, result["data"]["total_solved"])
        self.assertNotIn("bullet_point", result["data"])

    def test_github_uses_profile_repo_count_and_labels_the_sample(self):
        def provider(request):
            self.assertEqual("Bearer fixture-public-token", request.headers["Authorization"])
            if request.url.path.endswith("/repos"):
                return httpx.Response(200, json=[
                    {"name": "alpha", "language": "Python", "stargazers_count": 2, "private": False},
                    {"name": "private", "language": "Go", "stargazers_count": 50, "private": True},
                ])
            return httpx.Response(200, json={"login": "sample", "public_repos": 45})

        with patch.dict(os.environ, {"GITHUB_TOKEN": "fixture-public-token"}):
            result = fetch_github_summary("sample", transport=httpx.MockTransport(provider))
        self.assertEqual("ok", result["status"])
        self.assertEqual(45, result["data"]["public_repos"])
        self.assertEqual(1, result["data"]["sample_size"])
        self.assertEqual(2, result["data"]["total_stars"])
