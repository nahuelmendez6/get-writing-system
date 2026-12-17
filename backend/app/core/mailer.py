"""Shared non-PII SMTP email transport helper supporting HTML & inline CID logos."""

from __future__ import annotations

import asyncio
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from typing import Literal

from app.core.config import settings
from app.core.logging import logger

MailChannel = Literal[
    "smtp",
    "smtp_unconfigured",
    "no_recipient_email",
    "smtp_error",
]


@dataclass(frozen=True)
class InlineImage:
    """Inline image payload attached to an HTML email via Content-ID (cid:)."""

    cid: str
    data: bytes
    subtype: str = "png"
    filename: str = "logo.png"


@dataclass(frozen=True)
class MailSendOutcome:
    """Zero-PII result of attempting a single SMTP email delivery."""

    sent: bool
    channel: MailChannel
    detail: str


def _format_from_header(raw_from: str) -> str:
    cleaned = raw_from.strip()
    if "<" in cleaned and ">" in cleaned:
        return cleaned
    return f"Get Idiomas <{cleaned}>"


def build_email_message(
    *,
    recipient_email: str,
    subject: str,
    body: str,
    html_body: str | None = None,
    inline_images: list[InlineImage] | None = None,
    from_email: str | None = None,
) -> EmailMessage:
    """Build a standards-compliant plain-text or multipart/alternative+related EmailMessage."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = _format_from_header(from_email or settings.SMTP_FROM_EMAIL)
    msg["To"] = recipient_email.strip()
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="getidiomas.com")
    msg.set_content(body)

    if html_body:
        msg.add_alternative(html_body, subtype="html")
        if inline_images:
            payload_parts = msg.get_payload()
            if isinstance(payload_parts, list) and payload_parts:
                html_part = payload_parts[-1]
                if isinstance(html_part, EmailMessage):
                    for img in inline_images:
                        html_part.add_related(
                            img.data,
                            maintype="image",
                            subtype=img.subtype,
                            cid=f"<{img.cid}>",
                            filename=img.filename,
                        )

    return msg


def send_plain_text_email(
    *,
    recipient_email: str | None,
    subject: str,
    body: str,
    html_body: str | None = None,
    inline_images: list[InlineImage] | None = None,
    context: str = "email",
    timeout: float = 10.0,
) -> MailSendOutcome:
    """Send a UTF-8 email (plain text + optional branded HTML/CID) via SMTP.

    Supports STARTTLS (port 587), implicit SSL (port 465), or plain local SMTP.
    Never raises on SMTP errors and never logs PII.
    """
    cleaned_recipient = (recipient_email or "").strip()
    if not cleaned_recipient:
        return MailSendOutcome(
            sent=False,
            channel="no_recipient_email",
            detail="Sin correo electrónico de destinatario.",
        )

    smtp_host = settings.SMTP_HOST.strip()
    if not smtp_host:
        logger.info(
            "SMTP_HOST unset; skipping live email send",
            extra={"email_context": context},
        )
        return MailSendOutcome(
            sent=False,
            channel="smtp_unconfigured",
            detail="SMTP no configurado en entorno local.",
        )

    msg = build_email_message(
        recipient_email=cleaned_recipient,
        subject=subject,
        body=body,
        html_body=html_body,
        inline_images=inline_images,
    )

    try:
        if settings.SMTP_PORT == 465:
            with smtplib.SMTP_SSL(
                smtp_host, settings.SMTP_PORT, timeout=timeout
            ) as server:
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(
                smtp_host, settings.SMTP_PORT, timeout=timeout
            ) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
    except Exception as exc:
        logger.warning(
            "SMTP delivery failed",
            extra={"email_context": context, "error_type": type(exc).__name__},
        )
        return MailSendOutcome(
            sent=False,
            channel="smtp_error",
            detail="No se pudo entregar el correo a través del servidor SMTP.",
        )

    return MailSendOutcome(
        sent=True,
        channel="smtp",
        detail="Correo enviado correctamente.",
    )


async def send_plain_text_email_async(
    *,
    recipient_email: str | None,
    subject: str,
    body: str,
    html_body: str | None = None,
    inline_images: list[InlineImage] | None = None,
    context: str = "email",
    timeout: float = 10.0,
) -> MailSendOutcome:
    """Async wrapper around send_plain_text_email to avoid blocking the event loop."""
    return await asyncio.to_thread(
        send_plain_text_email,
        recipient_email=recipient_email,
        subject=subject,
        body=body,
        html_body=html_body,
        inline_images=inline_images,
        context=context,
        timeout=timeout,
    )
