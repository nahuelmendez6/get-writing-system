"""Unit tests for shared SMTP mailer, password generator, and welcome emails."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from typing import Any

import pytest

from app.core import mailer
from app.core.config import settings
from app.core.student_code import generate_initial_password
from app.core.welcome_email import WelcomeEmailSender
from app.models.academic import UserRole


class _FakeSMTP:
    """In-memory SMTP stub recording calls and sent EmailMessage payloads."""

    sent_messages: list[EmailMessage] = []
    started_tls: bool = False
    logged_in: tuple[str, str] | None = None
    raise_on_send: Exception | None = None

    def __init__(self, host: str, port: int, timeout: float = 10.0) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout

    def __enter__(self) -> _FakeSMTP:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def starttls(self) -> None:
        type(self).started_tls = True

    def login(self, username: str, password: str) -> None:
        type(self).logged_in = (username, password)

    def send_message(self, msg: EmailMessage) -> None:
        exc = type(self).raise_on_send
        if exc is not None:
            raise exc
        type(self).sent_messages.append(msg)


def test_generate_initial_password_format_and_entropy() -> None:
    """Generated passwords are readable, unambiguous, and mix upper/lower/digits."""
    ambiguous = set("0Oo1lI")
    seen: set[str] = set()
    for _ in range(30):
        pw = generate_initial_password()
        assert len(pw) == 10
        assert not (set(pw) & ambiguous)
        assert any(c.isupper() for c in pw)
        assert any(c.islower() for c in pw)
        assert any(c.isdigit() for c in pw)
        seen.add(pw)
    assert len(seen) == 30


def test_send_plain_text_email_unconfigured_and_missing_recipient(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Graceful fallbacks when recipient or SMTP_HOST is empty."""
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    no_recipient = mailer.send_plain_text_email(
        recipient_email="   ",
        subject="Test",
        body="Hola",
    )
    assert no_recipient.sent is False
    assert no_recipient.channel == "no_recipient_email"

    unconfigured = mailer.send_plain_text_email(
        recipient_email="user@example.com",
        subject="Test",
        body="Hola",
    )
    assert unconfigured.sent is False
    assert unconfigured.channel == "smtp_unconfigured"


def test_send_plain_text_email_starttls_and_ssl(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Supports STARTTLS on port 587 and implicit SSL on port 465."""
    _FakeSMTP.sent_messages = []
    _FakeSMTP.started_tls = False
    _FakeSMTP.logged_in = None
    _FakeSMTP.raise_on_send = None

    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USE_TLS", True)
    monkeypatch.setattr(settings, "SMTP_USERNAME", "mailer@example.test")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "secret")
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "no-reply@getidiomas.test")
    monkeypatch.setattr(smtplib, "SMTP", _FakeSMTP)

    res = mailer.send_plain_text_email(
        recipient_email="destino@example.test",
        subject="Prueba STARTTLS",
        body="Contenido",
    )
    assert res.sent is True
    assert res.channel == "smtp"
    assert _FakeSMTP.started_tls is True
    assert _FakeSMTP.logged_in == ("mailer@example.test", "secret")
    assert len(_FakeSMTP.sent_messages) == 1
    assert _FakeSMTP.sent_messages[0]["To"] == "destino@example.test"

    # Implicit SSL on port 465
    _FakeSMTP.sent_messages = []
    _FakeSMTP.started_tls = False
    monkeypatch.setattr(settings, "SMTP_PORT", 465)
    monkeypatch.setattr(smtplib, "SMTP_SSL", _FakeSMTP)

    res_ssl = mailer.send_plain_text_email(
        recipient_email="ssl@example.test",
        subject="Prueba SSL",
        body="Contenido SSL",
    )
    assert res_ssl.sent is True
    assert _FakeSMTP.started_tls is False
    assert len(_FakeSMTP.sent_messages) == 1


def test_send_plain_text_email_error_never_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SMTP connection/send errors are caught and returned as smtp_error."""
    _FakeSMTP.raise_on_send = OSError("connection refused")
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(smtplib, "SMTP", _FakeSMTP)

    outcome = mailer.send_plain_text_email(
        recipient_email="destino@example.test",
        subject="Prueba error",
        body="Hola",
    )
    assert outcome.sent is False
    assert outcome.channel == "smtp_error"
    _FakeSMTP.raise_on_send = None


@pytest.mark.asyncio
async def test_welcome_email_sender_templates_and_channels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WelcomeEmailSender formats role credentials and honors send_email flag."""
    captured: list[dict[str, Any]] = []

    async def _fake_send(**kwargs: Any) -> mailer.MailSendOutcome:
        captured.append(kwargs)
        return mailer.MailSendOutcome(sent=True, channel="smtp", detail="OK")

    monkeypatch.setattr(
        "app.core.welcome_email.send_plain_text_email_async", _fake_send
    )

    delivery = await WelcomeEmailSender.send_welcome_credentials(
        first_name="Elena",
        full_name="Elena Ruiz",
        role=UserRole.TEACHER,
        recipient_email="elena@getidiomas.test",
        initial_password="Abc234XyZ9",
        send_email=True,
    )
    assert delivery.email_sent is True
    assert delivery.delivery_channel == "smtp"
    assert len(captured) == 1
    assert "elena@getidiomas.test" in captured[0]["body"]
    assert "Abc234XyZ9" in captured[0]["body"]

    disabled = await WelcomeEmailSender.send_welcome_credentials(
        first_name="Elena",
        full_name="Elena Ruiz",
        role=UserRole.TEACHER,
        recipient_email="elena@getidiomas.test",
        initial_password="Abc234XyZ9",
        send_email=False,
    )
    assert disabled.email_sent is False
    assert disabled.delivery_channel == "disabled"
    assert "Abc234XyZ9" in disabled.shareable_message
