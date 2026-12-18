"""Unit tests for shared SMTP mailer, password generator, and welcome emails."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage
from typing import Any

import pytest

from app.core import mailer
from app.core.config import settings
from app.core.email_templates import (
    LOGO_CID,
    load_logo_inline_images,
    render_communication_copy_html,
    render_family_summary_html,
    render_welcome_credentials_html,
)
from app.core.student_code import generate_initial_password
from app.core.welcome_email import WelcomeEmailSender
from app.homework.email_delivery import FamilyEmailSender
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


def test_html_email_templates_brand_logo_and_xss_escaping() -> None:
    """All branded HTML templates include Get Idiomas palette, CID logo, and escape HTML."""
    logos = load_logo_inline_images()
    assert len(logos) == 1
    assert logos[0].cid == LOGO_CID
    assert logos[0].data.startswith(b"\x89PNG")

    welcome_html = render_welcome_credentials_html(
        greeting_name="Sofía <script>alert(1)</script>",
        role_label="Estudiante",
        login_email="sofia@getidiomas.com",
        initial_password="Abc234XyZ9",
        student_access_code="GET3-SOFIA-01",
        linked_children_lines=None,
        login_url="https://app.getidiomas.com/login",
        student_code_url="https://app.getidiomas.com/login/codigo",
        is_student=True,
        is_parent=False,
        has_logo=True,
    )
    assert f"cid:{LOGO_CID}" in welcome_html
    assert "#0d3471" in welcome_html
    assert "#c81414" in welcome_html
    assert "Abc234XyZ9" in welcome_html
    assert "GET3-SOFIA-01" in welcome_html
    assert "<script>" not in welcome_html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in welcome_html

    family_html = render_family_summary_html(
        student_first_name="Lucas",
        level_name="GET 3",
        week_label="Semana del 14 dic",
        blocks={
            "what_we_worked_on": "Present simple & <bold>vocabulario</bold>",
            "effort_and_consistency": "Completó 4 de 4 packs.",
            "strengths_and_next_steps": "Muy bien con Phonics.",
            "home_tip_2min": "Practicad 3 frases en la cena.",
        },
        report_url="https://app.getidiomas.com/family-report/tok123",
        has_logo=True,
    )
    assert f"cid:{LOGO_CID}" in family_html
    assert "Weekly English summary for Lucas" in family_html
    assert "https://app.getidiomas.com/family-report/tok123" in family_html
    assert "Practicad 3 frases en la cena." in family_html
    assert "<bold>" not in family_html

    comm_html = render_communication_copy_html(
        sender_name="Laura Gómez",
        course_name="GET 3 Martes",
        course_code="GET3-TUE",
        subject="Aviso importante",
        message_body="Recordad traer el booklet.\nGracias!",
        student_name="Lucas Martín",
        is_private=True,
        portal_login_url="https://app.getidiomas.com/login",
        has_logo=True,
    )
    assert f"cid:{LOGO_CID}" in comm_html
    assert "Private" in comm_html
    assert "Recordad traer el booklet.<br />Gracias!" in comm_html


def test_family_email_sender_attaches_multipart_html_and_inline_logo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """FamilyEmailSender dispatches multipart/alternative HTML with embedded PNG logo."""
    _FakeSMTP.sent_messages = []
    _FakeSMTP.started_tls = False
    _FakeSMTP.logged_in = None
    _FakeSMTP.raise_on_send = None

    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USE_TLS", True)
    monkeypatch.setattr(settings, "SMTP_USERNAME", "user@example.test")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "pass")
    monkeypatch.setattr(
        settings, "SMTP_FROM_EMAIL", "notificaciones@mail.getidiomas.com"
    )
    monkeypatch.setattr(smtplib, "SMTP", _FakeSMTP)

    result = FamilyEmailSender.send_family_summary_email(
        recipient_email="familia@example.test",
        student_first_name="Mia",
        level_name="GET 3",
        week_label="Semana 14 dic",
        blocks={
            "what_we_worked_on": "Animals & have got",
            "effort_and_consistency": "Excelente constancia",
            "strengths_and_next_steps": "Reforzar spelling",
            "home_tip_2min": "Preguntad 2 palabras en inglés",
        },
        report_url="https://app.getidiomas.com/family-report/abc",
    )
    assert result.email_sent is True
    assert len(_FakeSMTP.sent_messages) == 1
    sent_msg = _FakeSMTP.sent_messages[0]
    assert sent_msg["From"] == "Get Idiomas <notificaciones@mail.getidiomas.com>"
    assert sent_msg.is_multipart() is True

    content_types = [part.get_content_type() for part in sent_msg.walk()]
    assert "text/plain" in content_types
    assert "text/html" in content_types
    assert "image/png" in content_types

