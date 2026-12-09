import os
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from pydantic import ValidationError

from config import Settings, get_settings


PROD = dict(
    environment="production",
    database_url="postgresql://x",
    secret_key="k" * 40,
    frontend_url="https://app.careerpilot.in",
    cookie_secure=True,
    email_from="hello@careerpilot.in",
    resend_api_key="re_test",
)


class SettingsTests(TestCase):
    def test_production_rejects_insecure_cookie(self):
        with self.assertRaises(ValidationError):
            Settings(**{**PROD, "cookie_secure": False})

    def test_production_rejects_localhost_frontend(self):
        with self.assertRaises(ValidationError):
            Settings(**{**PROD, "frontend_url": "http://localhost:5173"})

    def test_production_requires_gemini_model_when_key_set(self):
        with self.assertRaises(ValidationError):
            Settings(**{**PROD, "google_api_key": "abc", "gemini_model": None})

    def test_valid_production_settings(self):
        settings = Settings(**{**PROD, "google_api_key": "abc", "gemini_model": "gemini-x"})
        self.assertTrue(settings.cookie_secure)

    def test_development_allows_local_defaults(self):
        settings = Settings(environment="development", frontend_url="http://localhost:5173")
        self.assertFalse(settings.cookie_secure)
        self.assertEqual(settings.session_days, 7)

    def test_tavily_legacy_alias_is_read(self):
        with patch.dict(os.environ, {"TAVILY_SEARCH_API_KEY": "abc"}, clear=True):
            self.assertEqual(get_settings().tavily_api_key, "abc")

    def test_tavily_primary_name_wins(self):
        with patch.dict(
            os.environ, {"TAVILY_API_KEY": "primary", "TAVILY_SEARCH_API_KEY": "alt"}, clear=True
        ):
            self.assertEqual(get_settings().tavily_api_key, "primary")

    def test_cors_origins_parsed_from_comma_list(self):
        with patch.dict(os.environ, {"CORS_ORIGINS": "https://a.in, https://b.in"}, clear=True):
            self.assertEqual(get_settings().cors_origins, ["https://a.in", "https://b.in"])

    def test_blank_keys_are_none(self):
        with patch.dict(os.environ, {"SERPAPI_API_KEY": "  "}, clear=True):
            self.assertIsNone(get_settings().serpapi_api_key)
