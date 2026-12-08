"""SMTP email delivery and WhatsApp-ready formatting for family summaries (HW-BE-06)."""

import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Any

from app.core.config import settings
from app.core.logging import logger


def build_family_report_url(raw_share_token: str) -> str:
    """Build the public mobile-friendly family report URL (zero PII in path)."""
    base = settings.FRONTEND_PUBLIC_BASE_URL.rstrip("/")
    return f"{base}/family-report/{raw_share_token}"


def format_whatsapp_summary_text(
    *,
    student_first_name: str,
    level_name: str,
    week_label: str,
    blocks: dict[str, Any],
    report_url: str,
) -> str:
    """Format a warm Spanish summary ready to paste into WhatsApp or email."""
    return (
        f"Resumen semanal de inglés de {student_first_name} "
        f"({level_name} · {week_label}):\n\n"
        f"• Qué hemos trabajado: {blocks.get('what_we_worked_on', '')}\n"
        f"• Constancia: {blocks.get('effort_and_consistency', '')}\n"
        f"• Fortalezas y siguientes pasos: "
        f"{blocks.get('strengths_and_next_steps', '')}\n"
        f"• Idea de 2 min en casa: {blocks.get('home_tip_2min', '')}\n\n"
        f"Ver informe completo: {report_url}"
    )


@dataclass(frozen=True)
class EmailDeliveryResult:
    """Non-PII outcome of attempting SMTP delivery of a weekly family report."""

    email_sent: bool
    delivery_channel: str
    detail: str


class FamilyEmailSender:
    """Delivers weekly Spanish family reports via SMTP when configured."""

    @staticmethod
    def send_family_summary_email(
        *,
        recipient_email: str | None,
        student_first_name: str,
        level_name: str,
        week_label: str,
        blocks: dict[str, Any],
        report_url: str,
    ) -> EmailDeliveryResult:
        """Send family report email over SMTP, or cleanly fall back to link-only."""
        if not recipient_email or not recipient_email.strip():
            return EmailDeliveryResult(
                email_sent=False,
                delivery_channel="link_only",
                detail="Sin email de destinatario configurado; enlace público listo.",
            )

        smtp_host = settings.SMTP_HOST.strip()
        if not smtp_host:
            logger.info(
                "SMTP_HOST unset; skipping live email send and returning share link",
                extra={"level_name": level_name},
            )
            return EmailDeliveryResult(
                email_sent=False,
                delivery_channel="smtp_unconfigured",
                detail="SMTP no configurado en entorno local; enlace público generado.",
            )

        body = format_whatsapp_summary_text(
            student_first_name=student_first_name,
            level_name=level_name,
            week_label=week_label,
            blocks=blocks,
            report_url=report_url,
        )
        msg = EmailMessage()
        msg["Subject"] = (
            f"Get Idiomas · Resumen semanal de {student_first_name} ({week_label})"
        )
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = recipient_email.strip()
        msg.set_content(body)

        try:
            with smtplib.SMTP(smtp_host, settings.SMTP_PORT, timeout=10) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
        except Exception as exc:
            logger.warning(
                "SMTP delivery failed for family summary",
                extra={"error_type": type(exc).__name__},
            )
            return EmailDeliveryResult(
                email_sent=False,
                delivery_channel="smtp_error",
                detail="No se pudo enviar por SMTP; enlace público disponible.",
            )

        return EmailDeliveryResult(
            email_sent=True,
            delivery_channel="smtp",
            detail="Informe enviado por email correctamente.",
        )
