from datetime import datetime, timedelta, timezone
import os
from unittest import TestCase
from unittest.mock import patch

import httpx

from support import ApiHarness

from config import Settings
from services import usage
from services.llm_client import LLMUnavailable, generate_json


NOON = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
LIMITS = Settings(llm_daily_quota=2, search_hourly_quota=2)


class UsageTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        self.user = self.h.make_user("asha@example.com")
        self.other = self.h.make_user("ravi@example.com")

    def tearDown(self):
        self.h.close()

    def test_record_and_count_today(self):
        usage.record(self.h.db, user_id=self.user.id, provider="gemini", feature="tailor", now=NOON)
        usage.record(self.h.db, user_id=self.user.id, provider="gemini", feature="tailor",
                     now=NOON - timedelta(days=1))
        summary = usage.usage_summary(self.h.db, self.user.id, now=NOON, settings=LIMITS)
        self.assertEqual(1, summary["gemini"]["used"])
        self.assertEqual(2, summary["gemini"]["limit"])

    def test_errors_do_not_count_against_quota(self):
        usage.record(self.h.db, user_id=self.user.id, provider="gemini", feature="t",
                     status="error", now=NOON)
        self.assertEqual(0, usage.usage_summary(self.h.db, self.user.id, now=NOON, settings=LIMITS)["gemini"]["used"])

    def test_quota_exceeded_after_limit(self):
        for _ in range(2):
            usage.record(self.h.db, user_id=self.user.id, provider="gemini", feature="t", now=NOON)
        with self.assertRaises(usage.QuotaExceeded) as caught:
            usage.check_quota(self.h.db, user_id=self.user.id, provider="gemini", now=NOON, settings=LIMITS)
        self.assertEqual(datetime(2026, 12, 10, tzinfo=timezone.utc), caught.exception.resets_at)

    def test_quota_is_per_user(self):
        for _ in range(2):
            usage.record(self.h.db, user_id=self.other.id, provider="gemini", feature="t", now=NOON)
        usage.check_quota(self.h.db, user_id=self.user.id, provider="gemini", now=NOON, settings=LIMITS)

    def test_quota_window_resets_next_utc_day(self):
        for _ in range(2):
            usage.record(self.h.db, user_id=self.user.id, provider="gemini", feature="t", now=NOON)
        usage.check_quota(self.h.db, user_id=self.user.id, provider="gemini",
                          now=NOON + timedelta(hours=13), settings=LIMITS)

    def test_search_quota_is_rolling_hour(self):
        for minutes in (50, 10):
            usage.record(self.h.db, user_id=self.user.id, provider="search", feature="discovery",
                         now=NOON - timedelta(minutes=minutes))
        with self.assertRaises(usage.QuotaExceeded):
            usage.check_quota(self.h.db, user_id=self.user.id, provider="search", now=NOON, settings=LIMITS)
        usage.check_quota(self.h.db, user_id=self.user.id, provider="search",
                          now=NOON + timedelta(minutes=11), settings=LIMITS)

    def test_llm_client_converts_quota_to_unavailable(self):
        for _ in range(2):
            usage.record(self.h.db, user_id=self.user.id, provider="gemini", feature="t")
        settings = Settings(google_api_key="k", gemini_model="m", llm_daily_quota=2)
        with self.assertRaises(LLMUnavailable) as caught:
            generate_json(system="s", parts={"a": "b"}, response_schema={}, feature="t",
                          user_id=self.user.id, db=self.h.db, settings=settings,
                          transport=httpx.MockTransport(lambda request: httpx.Response(500)))
        self.assertEqual("quota", caught.exception.reason)

    def test_llm_client_records_usage_with_db(self):
        body = {"candidates": [{"content": {"parts": [{"text": "{}"}]}}],
                "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 4}}
        settings = Settings(google_api_key="k", gemini_model="m", llm_daily_quota=5)
        generate_json(system="s", parts={"a": "b"}, response_schema={}, feature="tailor",
                      user_id=self.user.id, db=self.h.db, settings=settings,
                      transport=httpx.MockTransport(lambda request: httpx.Response(200, json=body)))
        summary = usage.usage_summary(self.h.db, self.user.id, settings=settings)
        self.assertEqual(1, summary["gemini"]["used"])

    def test_in_flight_llm_call_reserves_last_slot_and_failed_call_releases_it(self):
        settings = Settings(google_api_key="k", gemini_model="m", llm_daily_quota=1)
        call = dict(system="s", parts={}, response_schema={}, feature="tailor", user_id=self.user.id,
                    db=self.h.db, settings=settings)
        body = {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}
        success = httpx.MockTransport(lambda _: httpx.Response(200, json=body))

        def in_flight(_):
            with self.assertRaises(LLMUnavailable) as blocked:
                generate_json(**call, transport=success)
            self.assertEqual("quota", blocked.exception.reason)
            return httpx.Response(503)

        with self.assertRaises(LLMUnavailable) as failed:
            generate_json(**call, transport=httpx.MockTransport(in_flight))
        self.assertEqual("upstream_error", failed.exception.reason)
        self.assertEqual({}, generate_json(**call, transport=success).data)

    def test_usage_endpoint_returns_own_counts_only(self):
        usage.record(self.h.db, user_id=self.other.id, provider="gemini", feature="t")
        self.h.login_as(self.user)
        response = self.h.client.get("/auth/me/usage")
        self.assertEqual(200, response.status_code)
        self.assertEqual(0, response.json()["gemini"]["used"])
        self.assertIn("resets_at", response.json()["search"])

    def test_search_route_returns_429_when_over_quota(self):
        self.h.login_as(self.user)
        with patch.dict(os.environ, {"SEARCH_HOURLY_QUOTA": "1"}):
            usage.record(self.h.db, user_id=self.user.id, provider="search", feature="discovery")
            response = self.h.client.post("/discovery/search?widen=true", json={"query": "python developer"})
        self.assertEqual(429, response.status_code)
        self.assertIn("Retry-After", response.headers)
