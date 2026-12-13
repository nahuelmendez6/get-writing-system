"""Helper for recording sanitized operational/security audit logs (zero secrets/PII)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import logger
from app.models.audit import AuditLogLevel, SystemAuditLog

_SENSITIVE_KEY_TOKENS = (
    "password",
    "secret",
    "token",
    "authorization",
    "api_key",
    "apikey",
    "dni",
    "cookie",
    "credential",
)


def _sanitize_value(value: Any, *, depth: int = 0) -> Any:
    """Recursively strip sensitive keys and bound string lengths for audit details."""
    if depth > 4:
        return "[truncated]"
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            key_lower = key_str.lower()
            if any(tok in key_lower for tok in _SENSITIVE_KEY_TOKENS):
                sanitized[key_str] = "[redacted]"
            else:
                sanitized[key_str] = _sanitize_value(v, depth=depth + 1)
        return sanitized
    if isinstance(value, (list, tuple)):
        return [_sanitize_value(item, depth=depth + 1) for item in value[:50]]
    if isinstance(value, str):
        return value[:500]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return str(value)[:500]


async def record_audit_event(
    db: AsyncSession,
    *,
    category: str,
    action: str,
    message: str,
    level: AuditLogLevel | str = AuditLogLevel.INFO,
    actor_user_id: uuid.UUID | None = None,
    actor_role: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    ip_address: str | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = False,
) -> SystemAuditLog | None:
    """Persist a sanitized SystemAuditLog entry without breaking the caller."""
    level_str = level.value if isinstance(level, AuditLogLevel) else str(level).upper()
    if level_str not in ("INFO", "WARNING", "ERROR"):
        level_str = "INFO"

    entry = SystemAuditLog(
        level=level_str,
        category=category[:40],
        action=action[:100],
        message=message[:1000],
        actor_user_id=actor_user_id,
        actor_role=actor_role[:20] if actor_role else None,
        target_type=target_type[:60] if target_type else None,
        target_id=str(target_id)[:100] if target_id is not None else None,
        ip_address=ip_address[:64] if ip_address else None,
        details_json=_sanitize_value(details) if details is not None else None,
    )
    try:
        db.add(entry)
        await db.flush()
        if commit:
            await db.commit()
        return entry
    except Exception as exc:  # pragma: no cover - defensive guard
        logger.warning(
            "Failed to persist audit event %s/%s: %s", category, action, str(exc)
        )
        return None
