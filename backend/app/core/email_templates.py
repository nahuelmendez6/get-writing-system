"""Branded HTML email templates matching Get Idiomas (Get 10) visual identity.

All templates use email-client-safe table layouts, inline CSS, strict HTML
escaping on dynamic values, and inline CID embedding for the Get Idiomas PNG
logo so images render reliably across Gmail, Outlook, Apple Mail, and local dev.
"""

from __future__ import annotations

import html
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.mailer import InlineImage

LOGO_CID = "get_idiomas_logo"
_LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "logo-get-idiomas.png"

_FONT_STACK = (
    "'Outfit', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, "
    "Helvetica, Arial, sans-serif"
)
_MONO_STACK = (
    "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "
    "'Liberation Mono', 'Courier New', monospace"
)


@lru_cache(maxsize=1)
def load_logo_inline_images() -> list[InlineImage]:
    """Load the optimized PNG Get Idiomas logo as a reusable CID inline attachment."""
    if not _LOGO_PATH.exists():
        return []
    return [
        InlineImage(
            cid=LOGO_CID,
            data=_LOGO_PATH.read_bytes(),
            subtype="png",
            filename="logo-get-idiomas.png",
        )
    ]


def _esc(value: str | None) -> str:
    return html.escape((value or "").strip(), quote=True)


def _esc_multiline(value: str | None) -> str:
    return _esc(value).replace("\n", "<br />")


def _render_base_layout(
    *,
    preheader: str,
    header_badge: str,
    header_title: str,
    header_subtitle: str,
    content_html: str,
    footer_note: str,
    has_logo: bool,
) -> str:
    """Wrap content HTML inside the Get Idiomas navy/crimson branded email shell."""
    logo_cell = (
        f"""
        <td width="64" valign="middle" style="padding-right:14px;">
          <div style="width:56px;height:56px;border-radius:50%;background-color:#ffffff;padding:3px;box-sizing:border-box;text-align:center;border:2px solid rgba(255,255,255,0.28);">
            <img src="cid:{LOGO_CID}" alt="Get Idiomas" width="50" height="50" style="display:block;width:50px;height:50px;border-radius:50%;object-fit:contain;" />
          </div>
        </td>
        """
        if has_logo
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(header_title)}</title>
</head>
<body style="margin:0;padding:0;background-color:#e8eef6;font-family:{_FONT_STACK};color:#1e293b;-webkit-font-smoothing:antialiased;">
  <!-- Preheader (invisible inbox preview text) -->
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;mso-hide:all;">
    {_esc(preheader)}
  </div>

  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color:#e8eef6;padding:28px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="max-width:600px;background-color:#ffffff;border-radius:20px;overflow:hidden;border:1px solid #cbd5e1;box-shadow:0 8px 24px rgba(13,52,113,0.10);">
          <!-- Top crimson brand accent bar -->
          <tr>
            <td style="height:5px;background-color:#c81414;font-size:0;line-height:0;">&nbsp;</td>
          </tr>

          <!-- Deep Navy Hero Header -->
          <tr>
            <td style="background-color:#0d3471;background-image:linear-gradient(135deg,#061734 0%,#0d3471 60%,#1e4fa4 100%);padding:26px 28px;">
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
                <tr>
                  {logo_cell}
                  <td valign="middle">
                    <span style="display:inline-block;padding:3px 10px;border-radius:999px;background-color:#c81414;color:#ffffff;font-size:10px;font-weight:700;letter-spacing:0.8px;text-transform:uppercase;margin-bottom:8px;">
                      {_esc(header_badge)}
                    </span>
                    <div style="font-size:21px;font-weight:800;color:#ffffff;line-height:1.25;letter-spacing:-0.2px;">
                      {_esc(header_title)}
                    </div>
                    <div style="font-size:13px;color:#cbd5e1;margin-top:4px;line-height:1.4;">
                      {_esc(header_subtitle)}
                    </div>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- Main Body Content -->
          <tr>
            <td style="padding:28px 28px 24px 28px;">
              {content_html}
            </td>
          </tr>

          <!-- Footer -->
          <tr>
            <td style="background-color:#f8fafc;border-top:1px solid #e2e8f0;padding:18px 28px;">
              <p style="margin:0 0 6px 0;font-size:12px;font-weight:700;color:#0d3471;">
                Get Idiomas &middot; Plataforma Get 10
              </p>
              <p style="margin:0;font-size:11px;color:#64748b;line-height:1.5;">
                {_esc(footer_note)}
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def render_welcome_credentials_html(
    *,
    greeting_name: str,
    role_label: str,
    login_email: str | None,
    initial_password: str | None,
    student_access_code: str | None,
    linked_children_lines: list[str] | None,
    login_url: str,
    student_code_url: str,
    is_student: bool,
    is_parent: bool,
    has_logo: bool = True,
) -> str:
    """Render branded HTML welcome email with credentials and role-aware CTAs."""
    cred_rows: list[str] = []

    if login_email:
        cred_rows.append(
            f"""
            <tr>
              <td style="padding:8px 0;border-bottom:1px solid #dbeafe;">
                <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:#475569;margin-bottom:4px;">
                  Usuario (correo electr&oacute;nico)
                </div>
                <div style="font-family:{_MONO_STACK};font-size:14px;font-weight:700;color:#0f172a;word-break:break-all;">
                  {_esc(login_email)}
                </div>
              </td>
            </tr>
            """
        )

    if initial_password:
        cred_rows.append(
            f"""
            <tr>
              <td style="padding:10px 0;{('border-bottom:1px solid #dbeafe;' if student_access_code else '')}">
                <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:#475569;margin-bottom:6px;">
                  Contrase&ntilde;a inicial
                </div>
                <span style="display:inline-block;padding:6px 14px;border-radius:10px;background-color:#ffffff;border:1px solid #9ac4ea;font-family:{_MONO_STACK};font-size:16px;font-weight:800;color:#0d3471;letter-spacing:0.8px;">
                  {_esc(initial_password)}
                </span>
              </td>
            </tr>
            """
        )

    if student_access_code:
        cred_rows.append(
            f"""
            <tr>
              <td style="padding:10px 0 2px 0;">
                <div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.5px;color:#475569;margin-bottom:6px;">
                  C&oacute;digo de acceso r&aacute;pido de alumno
                </div>
                <span style="display:inline-block;padding:6px 14px;border-radius:10px;background-color:#fef2f2;border:1px solid #fecaca;font-family:{_MONO_STACK};font-size:16px;font-weight:800;color:#c81414;letter-spacing:0.8px;">
                  {_esc(student_access_code)}
                </span>
              </td>
            </tr>
            """
        )

    children_block = ""
    if linked_children_lines:
        child_items = "".join(
            f'<li style="margin:4px 0;font-size:13px;color:#1e293b;">{_esc(line)}</li>'
            for line in linked_children_lines
        )
        children_block = f"""
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin-top:16px;background-color:#ecfdf5;border:1px solid #a7f3d0;border-radius:14px;">
          <tr>
            <td style="padding:14px 18px;">
              <div style="font-size:12px;font-weight:800;color:#065f46;margin-bottom:6px;">
                Alumnos vinculados
              </div>
              <ul style="margin:0;padding-left:18px;">
                {child_items}
              </ul>
            </td>
          </tr>
        </table>
        """

    cta_buttons: list[str] = []
    if is_student and student_access_code:
        cta_buttons.append(
            f"""
            <a href="{_esc(student_code_url)}" style="display:inline-block;padding:12px 22px;border-radius:12px;background-color:#c81414;color:#ffffff;font-size:13px;font-weight:700;text-decoration:none;margin:4px 6px 4px 0;">
              Entrar con c&oacute;digo r&aacute;pido
            </a>
            """
        )
        if login_email and initial_password:
            cta_buttons.append(
                f"""
                <a href="{_esc(login_url)}" style="display:inline-block;padding:12px 22px;border-radius:12px;background-color:#0d3471;color:#ffffff;font-size:13px;font-weight:700;text-decoration:none;margin:4px 0;">
                  Entrar con correo y contrase&ntilde;a
                </a>
                """
            )
    else:
        cta_buttons.append(
            f"""
            <a href="{_esc(login_url)}" style="display:inline-block;padding:12px 24px;border-radius:12px;background-color:#0d3471;color:#ffffff;font-size:13px;font-weight:700;text-decoration:none;margin:4px 6px 4px 0;">
              Acceder a Get Idiomas
            </a>
            """
        )
        if is_parent and linked_children_lines:
            cta_buttons.append(
                f"""
                <a href="{_esc(student_code_url)}" style="display:inline-block;padding:11px 18px;border-radius:12px;background-color:#ffffff;border:1px solid #cbd5e1;color:#0d3471;font-size:13px;font-weight:700;text-decoration:none;margin:4px 0;">
                  Acceso alumnos (c&oacute;digo)
                </a>
                """
            )

    security_tip = ""
    if initial_password:
        security_tip = """
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin-top:20px;background-color:#fffbeb;border:1px solid #fde68a;border-radius:14px;">
          <tr>
            <td style="padding:12px 16px;font-size:12px;color:#92400e;line-height:1.5;">
              <strong>Consejo de seguridad:</strong> por tu privacidad, te recomendamos cambiar tu contrase&ntilde;a tras tu primer inicio de sesi&oacute;n.
            </td>
          </tr>
        </table>
        """

    content_html = f"""
      <p style="margin:0 0 12px 0;font-size:16px;font-weight:700;color:#0f172a;">
        &iexcl;Hola {_esc(greeting_name)}!
      </p>
      <p style="margin:0 0 18px 0;font-size:14px;color:#334155;line-height:1.6;">
        Te damos la bienvenida a <strong>Get Idiomas</strong>. Ya tienes activa tu cuenta con perfil de <strong>{_esc(role_label)}</strong>. A continuaci&oacute;n encontrarás tus credenciales de acceso:
      </p>

      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color:#f0f5fc;border:1px solid #c5dcf3;border-left:4px solid #0d3471;border-radius:14px;">
        <tr>
          <td style="padding:16px 20px;">
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0">
              {''.join(cred_rows)}
            </table>
          </td>
        </tr>
      </table>

      {children_block}

      <div style="margin-top:22px;text-align:left;">
        {''.join(cta_buttons)}
      </div>

      {security_tip}
    """

    return _render_base_layout(
        preheader=f"Tus credenciales de acceso a Get Idiomas ({role_label}).",
        header_badge=f"Bienvenida · {role_label}",
        header_title="Tus credenciales de acceso",
        header_subtitle="Get Idiomas · Sistema educativo Get 10",
        content_html=content_html,
        footer_note=(
            "Este correo fue enviado automáticamente al dar de alta tu cuenta en "
            "Get Idiomas. Si no esperabas este mensaje, contacta con la dirección "
            "de la academia."
        ),
        has_logo=has_logo,
    )


def render_family_summary_html(
    *,
    student_first_name: str,
    level_name: str,
    week_label: str,
    blocks: dict[str, Any],
    report_url: str,
    has_logo: bool = True,
) -> str:
    """Render warm, mobile-friendly HTML weekly summary report for parents."""
    what_worked = str(blocks.get("what_we_worked_on", "") or "")
    effort = str(blocks.get("effort_and_consistency", "") or "")
    strengths = str(blocks.get("strengths_and_next_steps", "") or "")
    home_tip = str(blocks.get("home_tip_2min", "") or "")

    sections = [
        (
            "Qu&eacute; hemos trabajado esta semana",
            what_worked,
            "#f0f5fc",
            "#c5dcf3",
            "#0d3471",
            "#0d3471",
        ),
        (
            "Constancia y esfuerzo",
            effort,
            "#ecfdf5",
            "#a7f3d0",
            "#059669",
            "#065f46",
        ),
        (
            "Fortalezas y siguientes pasos",
            strengths,
            "#f0f9ff",
            "#bae6fd",
            "#0284c7",
            "#075985",
        ),
        (
            "Idea de 2 minutos en casa",
            home_tip,
            "#fffbeb",
            "#fde68a",
            "#d97706",
            "#92400e",
        ),
    ]

    cards_html: list[str] = []
    for title_html, body_text, bg, border, accent, title_color in sections:
        if not body_text.strip():
            continue
        cards_html.append(
            f"""
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin-bottom:14px;background-color:{bg};border:1px solid {border};border-left:4px solid {accent};border-radius:14px;">
              <tr>
                <td style="padding:14px 18px;">
                  <div style="font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:0.4px;color:{title_color};margin-bottom:6px;">
                    {title_html}
                  </div>
                  <div style="font-size:14px;color:#1e293b;line-height:1.6;">
                    {_esc_multiline(body_text)}
                  </div>
                </td>
              </tr>
            </table>
            """
        )

    content_html = f"""
      <p style="margin:0 0 10px 0;font-size:15px;font-weight:700;color:#0f172a;">
        Hola familia,
      </p>
      <p style="margin:0 0 18px 0;font-size:14px;color:#334155;line-height:1.6;">
        Os compartimos el resumen semanal de ingl&eacute;s de <strong>{_esc(student_first_name)}</strong> correspondiente al nivel <strong>{_esc(level_name)}</strong> ({_esc(week_label)}):
      </p>

      {''.join(cards_html)}

      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="margin-top:22px;">
        <tr>
          <td align="center">
            <a href="{_esc(report_url)}" style="display:inline-block;padding:13px 26px;border-radius:12px;background-color:#c81414;color:#ffffff;font-size:14px;font-weight:700;text-decoration:none;">
              Ver informe completo interactivo
            </a>
          </td>
        </tr>
        <tr>
          <td align="center" style="padding-top:10px;">
            <span style="font-size:11px;color:#64748b;">
              Acceso directo desde m&oacute;vil, sin necesidad de contrase&ntilde;a.
            </span>
          </td>
        </tr>
      </table>
    """

    return _render_base_layout(
        preheader=(
            f"Resumen semanal de inglés de {student_first_name} "
            f"({level_name} · {week_label})."
        ),
        header_badge=f"Informe Familiar · {level_name}",
        header_title=f"Resumen semanal de {student_first_name}",
        header_subtitle=week_label,
        content_html=content_html,
        footer_note=(
            "Informe pedagógico semanal revisado por el equipo docente de Get Idiomas. "
            "Gracias por acompañar su aprendizaje en casa."
        ),
        has_logo=has_logo,
    )


def render_communication_copy_html(
    *,
    sender_name: str,
    course_name: str,
    course_code: str,
    subject: str,
    message_body: str,
    student_name: str | None,
    is_private: bool,
    portal_login_url: str,
    has_logo: bool = True,
) -> str:
    """Render branded HTML email copy for teacher <-> family communications."""
    private_pill = (
        '<span style="display:inline-block;padding:3px 9px;border-radius:999px;background-color:#fef3c7;color:#92400e;border:1px solid #fde68a;font-size:11px;font-weight:700;margin-left:6px;">Privado</span>'
        if is_private
        else ""
    )
    student_row = (
        f'<div style="font-size:12px;color:#475569;margin-top:4px;"><strong>Alumno/a:</strong> {_esc(student_name)}</div>'
        if student_name
        else ""
    )

    content_html = f"""
      <p style="margin:0 0 14px 0;font-size:14px;color:#334155;line-height:1.6;">
        Has recibido una nueva comunicaci&oacute;n en la plataforma <strong>Get Idiomas</strong>:
      </p>

      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color:#f8fafc;border:1px solid #e2e8f0;border-radius:14px;margin-bottom:16px;">
        <tr>
          <td style="padding:14px 18px;">
            <div style="font-size:12px;color:#475569;">
              <strong>De:</strong> {_esc(sender_name)} {private_pill}
            </div>
            <div style="font-size:12px;color:#475569;margin-top:4px;">
              <strong>Curso:</strong> {_esc(course_name)} ({_esc(course_code)})
            </div>
            {student_row}
            <div style="font-size:14px;font-weight:800;color:#0d3471;margin-top:10px;">
              {_esc(subject)}
            </div>
          </td>
        </tr>
      </table>

      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color:#f0f5fc;border:1px solid #c5dcf3;border-left:4px solid #0d3471;border-radius:14px;">
        <tr>
          <td style="padding:16px 20px;font-size:14px;color:#0f172a;line-height:1.65;">
            {_esc_multiline(message_body)}
          </td>
        </tr>
      </table>

      <div style="margin-top:22px;text-align:left;">
        <a href="{_esc(portal_login_url)}" style="display:inline-block;padding:12px 24px;border-radius:12px;background-color:#0d3471;color:#ffffff;font-size:13px;font-weight:700;text-decoration:none;">
          Leer y responder en Get Idiomas
        </a>
      </div>
    """

    return _render_base_layout(
        preheader=f"Nuevo mensaje de {sender_name}: {subject}",
        header_badge=f"Comunicaciones · {course_code}",
        header_title=subject,
        header_subtitle=f"{course_name} · De {sender_name}",
        content_html=content_html,
        footer_note=(
            "Esta es una copia informativa de un mensaje enviado en Get Idiomas. "
            "Para responder, accede a la plataforma desde el botón superior."
        ),
        has_logo=has_logo,
    )
