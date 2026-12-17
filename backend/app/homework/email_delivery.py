"""SMTP email delivery and WhatsApp-ready formatting for family summaries (HW-BE-06)."""

from dataclasses import dataclass
from typing import Any

from app.core.config import settings
from app.core.email_templates import (
    load_logo_inline_images,
    render_family_summary_html,
)
from app.core.mailer import send_plain_text_email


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

        body = format_whatsapp_summary_text(
            student_first_name=student_first_name,
            level_name=level_name,
            week_label=week_label,
            blocks=blocks,
            report_url=report_url,
        )
        subject = f"Get Idiomas · Resumen semanal de {student_first_name} ({week_label})"
        inline_images = load_logo_inline_images()
        html_body = render_family_summary_html(
            student_first_name=student_first_name,
            level_name=level_name,
            week_label=week_label,
            blocks=blocks,
            report_url=report_url,
            has_logo=bool(inline_images),
        )
        outcome = send_plain_text_email(
            recipient_email=recipient_email,
            subject=subject,
            body=body,
            html_body=html_body,
            inline_images=inline_images,
            context=f"family_summary:{level_name}",
        )
        if outcome.channel == "smtp_unconfigured":
            return EmailDeliveryResult(
                email_sent=False,
                delivery_channel="smtp_unconfigured",
                detail="SMTP no configurado en entorno local; enlace público generado.",
            )
        if outcome.channel == "smtp_error":
            return EmailDeliveryResult(
                email_sent=False,
                delivery_channel="smtp_error",
                detail="No se pudo enviar por SMTP; enlace público disponible.",
            )
        if not outcome.sent:
            return EmailDeliveryResult(
                email_sent=False,
                delivery_channel="link_only",
                detail="Sin email de destinatario configurado; enlace público listo.",
            )
        return EmailDeliveryResult(
            email_sent=True,
            delivery_channel="smtp",
            detail="Informe enviado por email correctamente.",
        )
