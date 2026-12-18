"""Welcome credentials email delivery for newly created institutional users."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.core.config import settings
from app.core.email_templates import (
    load_logo_inline_images,
    render_welcome_credentials_html,
)
from app.core.mailer import send_plain_text_email_async
from app.models.academic import UserRole

WelcomeDeliveryChannel = Literal[
    "smtp",
    "smtp_unconfigured",
    "no_recipient_email",
    "smtp_error",
    "disabled",
]


@dataclass(frozen=True)
class WelcomeEmailDelivery:
    """Zero-PII delivery outcome plus ephemeral copyable message for the UI."""

    email_sent: bool
    delivery_channel: WelcomeDeliveryChannel
    recipient_email: str | None
    detail: str
    shareable_message: str


_ROLE_LABELS: dict[UserRole, str] = {
    UserRole.SUPERADMIN: "SuperAdmin",
    UserRole.ADMIN: "Management / Admin",
    UserRole.TEACHER: "Teacher",
    UserRole.PARENT: "Family",
    UserRole.STUDENT: "Student",
}


class WelcomeEmailSender:
    """Builds and delivers onboarding credential emails over SMTP."""

    @staticmethod
    def build_welcome_message(
        *,
        first_name: str,
        full_name: str,
        role: UserRole,
        login_email: str | None,
        initial_password: str | None,
        student_access_code: str | None = None,
        linked_children_lines: list[str] | None = None,
    ) -> tuple[str, str]:
        """Build a clear British English subject and plain-text onboarding body."""
        base_url = settings.FRONTEND_PUBLIC_BASE_URL.rstrip("/")
        login_url = f"{base_url}/login"
        student_code_url = f"{base_url}/login/codigo"
        role_label = _ROLE_LABELS.get(role, role.value)
        greeting_name = (first_name or full_name).strip() or "there"

        lines: list[str] = [
            f"Hello {greeting_name},",
            "",
            f"Welcome to Get Idiomas. Your account has been created ({role_label}).",
            "",
            "Your login credentials:",
        ]

        if login_email:
            lines.append(f"• Username (email address): {login_email}")
        if initial_password:
            lines.append(f"• Initial password: {initial_password}")
        if student_access_code:
            lines.append(f"• Quick student access code: {student_access_code}")

        if linked_children_lines:
            lines.append("")
            lines.append("Linked students:")
            for child_line in linked_children_lines:
                lines.append(f"• {child_line}")

        lines.append("")
        if role == UserRole.STUDENT:
            if student_access_code:
                lines.append(f"Quick access with code: {student_code_url}")
            if login_email and initial_password:
                lines.append(f"Sign in with email and password: {login_url}")
        else:
            lines.append(f"Sign in to the platform here: {login_url}")
            if role == UserRole.PARENT and linked_children_lines:
                lines.append(
                    f"Quick student access (with code): {student_code_url}"
                )

        if initial_password:
            lines.append("")
            lines.append(
                "For your security, we recommend changing your password after signing in for the first time."
            )

        lines.extend(["", "Kind regards,", "The Get Idiomas Team"])
        subject = "Get Idiomas · Your login credentials"
        return subject, "\n".join(lines)

    @classmethod
    async def send_welcome_credentials(
        cls,
        *,
        first_name: str,
        full_name: str,
        role: UserRole,
        recipient_email: str | None,
        initial_password: str | None,
        student_access_code: str | None = None,
        linked_children_lines: list[str] | None = None,
        send_email: bool = True,
    ) -> WelcomeEmailDelivery:
        """Attempt SMTP delivery of welcome credentials without failing user creation."""
        cleaned_email = (recipient_email or "").strip() or None
        subject, body = cls.build_welcome_message(
            first_name=first_name,
            full_name=full_name,
            role=role,
            login_email=cleaned_email,
            initial_password=initial_password,
            student_access_code=student_access_code,
            linked_children_lines=linked_children_lines,
        )

        if not send_email:
            return WelcomeEmailDelivery(
                email_sent=False,
                delivery_channel="disabled",
                recipient_email=cleaned_email,
                detail="Automatic email delivery is disabled for this registration.",
                shareable_message=body,
            )

        if not cleaned_email:
            return WelcomeEmailDelivery(
                email_sent=False,
                delivery_channel="no_recipient_email",
                recipient_email=None,
                detail="This account has no associated email address; copy the credentials to share them.",
                shareable_message=body,
            )

        inline_images = load_logo_inline_images()
        base_url = settings.FRONTEND_PUBLIC_BASE_URL.rstrip("/")
        html_body = render_welcome_credentials_html(
            greeting_name=(first_name or full_name).strip() or "there",
            role_label=_ROLE_LABELS.get(role, role.value),
            login_email=cleaned_email,
            initial_password=initial_password,
            student_access_code=student_access_code,
            linked_children_lines=linked_children_lines,
            login_url=f"{base_url}/login",
            student_code_url=f"{base_url}/login/codigo",
            is_student=role == UserRole.STUDENT,
            is_parent=role == UserRole.PARENT,
            has_logo=bool(inline_images),
        )

        outcome = await send_plain_text_email_async(
            recipient_email=cleaned_email,
            subject=subject,
            body=body,
            html_body=html_body,
            inline_images=inline_images,
            context=f"welcome_credentials:{role.value}",
        )

        if outcome.sent:
            return WelcomeEmailDelivery(
                email_sent=True,
                delivery_channel="smtp",
                recipient_email=cleaned_email,
                detail=f"Credentials emailed to {cleaned_email}.",
                shareable_message=body,
            )

        if outcome.channel == "smtp_unconfigured":
            return WelcomeEmailDelivery(
                email_sent=False,
                delivery_channel="smtp_unconfigured",
                recipient_email=cleaned_email,
                detail="SMTP is not configured in the local environment; copy the message to send it manually.",
                shareable_message=body,
            )

        return WelcomeEmailDelivery(
            email_sent=False,
            delivery_channel="smtp_error",
            recipient_email=cleaned_email,
            detail="Could not send the email via SMTP; copy the message to share it manually.",
            shareable_message=body,
        )
