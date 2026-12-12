"""Transactional email.

Production sends through Resend (https://resend.com) and refuses to run
without it. Development and test log the message instead and keep it in
`outbox` so tests can read links; nothing leaves the machine.
"""
import logging

import httpx

from config import Settings, get_settings


logger = logging.getLogger(__name__)
RESEND_ENDPOINT = "https://api.resend.com/emails"
outbox: list[dict] = []


class EmailNotConfigured(RuntimeError):
    pass


class EmailSendFailed(RuntimeError):
    pass


def send(to: str, subject: str, text: str, *, settings: Settings | None = None,
         transport: httpx.BaseTransport | None = None, idempotency_key: str | None = None) -> None:
    settings = settings or get_settings()
    message = {"to": to, "subject": subject, "text": text}
    if settings.resend_api_key and settings.email_from:
        headers = {"Authorization": f"Bearer {settings.resend_api_key}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        try:
            with httpx.Client(transport=transport, timeout=10) as client:
                response = client.post(
                    RESEND_ENDPOINT,
                    headers=headers,
                    json={"from": settings.email_from, "to": [to], "subject": subject, "text": text},
                )
        except httpx.HTTPError as error:
            raise EmailSendFailed(type(error).__name__) from error
        if response.status_code >= 300:
            raise EmailSendFailed(f"HTTP {response.status_code}")
        return
    if settings.environment == "production":
        raise EmailNotConfigured("EMAIL_FROM and RESEND_API_KEY must be set to send email.")
    outbox.append(message)
    logger.info("Email staged in the development outbox: %s", subject)
