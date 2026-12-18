"""Inter-service API key authentication for internal ai_service endpoints.

Enforces constant-time verification of ``INTERNAL_API_KEY`` via the
``X-Internal-API-Key`` header (or ``Authorization: Bearer <key>`` fallback)
and fails closed when ``ENVIRONMENT == "production"`` with an unset key.
"""

import hmac

from fastapi import Header, status

from app.core.config import settings
from app.core.exceptions import InternalAuthError
from app.core.logging import logger


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
        return parts[1].strip()
    return None


async def verify_internal_api_key(
    x_internal_api_key: str | None = Header(default=None, alias="X-Internal-API-Key"),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> None:
    """Validate inter-service credentials for internal homework endpoints."""
    expected_key = (settings.INTERNAL_API_KEY or "").strip()

    if not expected_key:
        if settings.ENVIRONMENT.strip().lower() == "production":
            logger.error(
                "Rejecting internal request: INTERNAL_API_KEY is unset in production."
            )
            raise InternalAuthError(
                message="INTERNAL_API_KEY is not configured in the production environment.",
                status_code=status.HTTP_401_UNAUTHORIZED,
                error_code="INTERNAL_AUTH_NOT_CONFIGURED",
            )
        logger.debug(
            "INTERNAL_API_KEY unset in %s mode; allowing local internal call.",
            settings.ENVIRONMENT,
        )
        return

    provided_key = (
        x_internal_api_key.strip()
        if x_internal_api_key and x_internal_api_key.strip()
        else _extract_bearer_token(authorization)
    )

    if not provided_key:
        raise InternalAuthError(
            message="Missing internal authentication credential (X-Internal-API-Key).",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="INTERNAL_AUTH_REQUIRED",
        )

    if not hmac.compare_digest(provided_key, expected_key):
        raise InternalAuthError(
            message="Invalid internal authentication credential.",
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="INTERNAL_AUTH_INVALID",
        )
