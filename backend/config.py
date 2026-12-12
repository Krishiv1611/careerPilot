"""Typed application settings, read from the environment.

`get_settings()` builds a fresh Settings each call (env reads are cheap) so
code and tests always see the current environment. `main.py` calls it once
at import so a misconfigured production deploy fails at boot.
"""
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


DEFAULT_CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
OPTIONAL_SECRETS = (
    "google_api_key",
    "gemini_model",
    "serpapi_api_key",
    "tavily_api_key",
    "github_app_id",
    "github_app_slug",
    "github_app_private_key",
    "github_client_id",
    "github_client_secret",
    "github_token",
    "email_from",
    "resend_api_key",
    "sentry_dsn",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", populate_by_name=True)

    environment: Literal["development", "test", "production"] = "development"
    database_url: str | None = None
    allow_sqlite_for_tests: bool = Field(
        default=False,
        validation_alias=AliasChoices("CAREERPILOT_ALLOW_SQLITE_FOR_TESTS", "allow_sqlite_for_tests"),
    )
    secret_key: str | None = None

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: list(DEFAULT_CORS_ORIGINS)
    )
    frontend_url: str = "http://localhost:5173"
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    session_days: int = 7
    auth_login_max_attempts: int = 5
    auth_login_window_seconds: int = 300

    google_api_key: str | None = None
    gemini_model: str | None = None
    serpapi_api_key: str | None = None
    tavily_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("TAVILY_API_KEY", "TAVILY_SEARCH_API_KEY", "tavily_api_key"),
    )

    github_app_id: str | None = None
    github_app_slug: str | None = None
    github_app_private_key: str | None = None
    github_client_id: str | None = None
    github_client_secret: str | None = None
    github_token: str | None = None
    github_mcp_url: str = "https://api.githubcopilot.com/mcp/"

    email_from: str | None = None
    resend_api_key: str | None = None
    sentry_dsn: str | None = None

    llm_daily_quota: int = 40
    search_hourly_quota: int = 10
    disabled_providers: Annotated[list[str], NoDecode] = Field(default_factory=list)

    @field_validator("disabled_providers", mode="before")
    @classmethod
    def _split_providers(cls, value):
        if isinstance(value, str):
            return [item.strip().lower() for item in value.split(",") if item.strip()]
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value):
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("cookie_samesite", "environment", mode="before")
    @classmethod
    def _lowercase(cls, value):
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator(*OPTIONAL_SECRETS, mode="before")
    @classmethod
    def _blank_is_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _production_guards(self):
        if self.environment != "production":
            return self
        problems = []
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true in production.")
        if "localhost" in self.frontend_url or "127.0.0.1" in self.frontend_url:
            problems.append("FRONTEND_URL must not point at localhost in production.")
        if self.google_api_key and not self.gemini_model:
            problems.append("GEMINI_MODEL is required when GOOGLE_API_KEY is set.")
        if not (self.email_from and self.resend_api_key):
            problems.append("EMAIL_FROM and RESEND_API_KEY are required in production (password reset).")
        if problems:
            raise ValueError(" ".join(problems))
        return self


def get_settings() -> Settings:
    return Settings()
