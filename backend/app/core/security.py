"""Reusable JWT authentication, password hashing, and RBAC dependencies."""

import base64
import hashlib
import hmac
import json
import os
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db_session
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.models.academic import User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)

SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
SCRYPT_SALT_BYTES = 16


def hash_password(plain: str) -> str:
    """Hash a plaintext password using hashlib.scrypt with a random 16-byte salt."""
    if not plain:
        raise ValueError("Password cannot be empty.")

    salt = os.urandom(SCRYPT_SALT_BYTES)
    derived = hashlib.scrypt(
        plain.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    salt_b64 = base64.urlsafe_b64encode(salt).decode("ascii")
    derived_b64 = base64.urlsafe_b64encode(derived).decode("ascii")
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt_b64}${derived_b64}"


def verify_password(plain: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored scrypt hash in constant time."""
    if not plain or not stored_hash:
        return False

    parts = stored_hash.split("$")
    if len(parts) != 6 or parts[0] != "scrypt":
        return False

    try:
        n_param = int(parts[1])
        r_param = int(parts[2])
        p_param = int(parts[3])
        salt = base64.urlsafe_b64decode(parts[4].encode("ascii"))
        expected = base64.urlsafe_b64decode(parts[5].encode("ascii"))
    except (ValueError, TypeError):
        return False

    if n_param <= 1 or r_param <= 0 or p_param <= 0 or not salt or not expected:
        return False

    try:
        candidate = hashlib.scrypt(
            plain.encode("utf-8"),
            salt=salt,
            n=n_param,
            r=r_param,
            p=p_param,
            dklen=len(expected),
        )
    except ValueError:
        return False

    return hmac.compare_digest(candidate, expected)


class TokenPayload(BaseModel):
    """Strict schema for decoded JWT access token claims (zero PII)."""

    sub: uuid.UUID
    role: UserRole
    type: Literal["access"]
    iat: int
    exp: int


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(f"{segment}{padding}".encode("ascii"))


def _sign_hs256(signing_input: str, secret: str) -> str:
    digest = hmac.new(
        secret.encode("utf-8"),
        signing_input.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return _b64url_encode(digest)


def create_access_token(
    *,
    user_id: uuid.UUID,
    role: UserRole,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed RFC 7519 HS256 JWT access token with zero user PII."""
    if settings.JWT_ALGORITHM != "HS256":
        raise ValueError(f"Unsupported JWT algorithm: {settings.JWT_ALGORITHM}")

    now = datetime.now(UTC)
    expire_delta = expires_delta or timedelta(
        minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )
    header_json = json.dumps(
        {"alg": settings.JWT_ALGORITHM, "typ": "JWT"},
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    payload_json = json.dumps(
        {
            "sub": str(user_id),
            "role": role.value,
            "type": "access",
            "iat": int(now.timestamp()),
            "exp": int((now + expire_delta).timestamp()),
        },
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")

    signing_input = f"{_b64url_encode(header_json)}.{_b64url_encode(payload_json)}"
    signature = _sign_hs256(signing_input, settings.JWT_SECRET_KEY)
    return f"{signing_input}.{signature}"


def decode_access_token(token: str) -> TokenPayload:
    """Verify signature, algorithm, expiration, and structure of an HS256 JWT."""
    parts = token.split(".")
    if len(parts) != 3:
        raise AuthenticationError("Token de acceso malformado.")

    header_b64, payload_b64, signature_b64 = parts
    try:
        header_raw = json.loads(_b64url_decode(header_b64).decode("utf-8"))
        payload_raw = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise AuthenticationError("Token de acceso inválido.") from exc

    if not isinstance(header_raw, dict) or not isinstance(payload_raw, dict):
        raise AuthenticationError("Token de acceso inválido.")

    if (
        header_raw.get("alg") != settings.JWT_ALGORITHM
        or settings.JWT_ALGORITHM != "HS256"
    ):
        raise AuthenticationError("Algoritmo de token no permitido.")

    expected_signature = _sign_hs256(
        f"{header_b64}.{payload_b64}",
        settings.JWT_SECRET_KEY,
    )
    if not hmac.compare_digest(signature_b64, expected_signature):
        raise AuthenticationError("Firma de token inválida.")

    try:
        payload = TokenPayload.model_validate(payload_raw)
    except ValidationError as exc:
        raise AuthenticationError("Claims de token inválidos.") from exc

    now_ts = int(datetime.now(UTC).timestamp())
    if payload.exp <= now_ts:
        raise AuthenticationError("Token de acceso expirado.")

    return payload


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> User:
    """Resolve and validate the authenticated active User from a Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Credenciales de autenticación requeridas.")

    token_payload = decode_access_token(credentials.credentials)

    stmt = select(User).where(User.id == token_payload.sub)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise AuthenticationError("Usuario no encontrado o cuenta inactiva.")

    return user


def require_role(*allowed_roles: UserRole) -> Callable[[User], Awaitable[User]]:
    """Build a FastAPI dependency enforcing allowed roles on authenticated users."""
    allowed_set = frozenset(allowed_roles)

    async def _role_guard(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if current_user.role not in allowed_set:
            raise AuthorizationError(
                "No tienes permisos suficientes para realizar esta operación."
            )
        return current_user

    return _role_guard


ADMIN_ROLES: frozenset[UserRole] = frozenset({UserRole.SUPERADMIN, UserRole.ADMIN})


def is_admin_role(role: UserRole) -> bool:
    """Return True if role has institutional admin or superadmin privileges."""
    return role in ADMIN_ROLES


require_superadmin = require_role(UserRole.SUPERADMIN)
require_admin_or_superadmin = require_role(UserRole.SUPERADMIN, UserRole.ADMIN)
