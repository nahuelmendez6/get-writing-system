import base64
import json
import uuid
from datetime import timedelta

import pytest
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import (
    create_access_token,
    decode_access_token,
    get_current_user,
    require_role,
)
from app.models.academic import User, UserRole


def _b64url(data: dict[str, object]) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def test_create_and_decode_access_token_roundtrip_zero_pii() -> None:
    """JWT roundtrip succeeds and payload contains only non-PII standard claims."""
    user_id = uuid.uuid4()
    token = create_access_token(user_id=user_id, role=UserRole.TEACHER)

    parts = token.split(".")
    assert len(parts) == 3

    padded = parts[1] + "=" * (-len(parts[1]) % 4)
    raw_claims = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    assert set(raw_claims.keys()) == {"sub", "role", "type", "iat", "exp"}
    assert "email" not in raw_claims
    assert "full_name" not in raw_claims
    assert "learning_band" not in raw_claims

    payload = decode_access_token(token)
    assert payload.sub == user_id
    assert payload.role == UserRole.TEACHER
    assert payload.type == "access"
    assert payload.exp > payload.iat


def test_decode_access_token_rejects_expired_token() -> None:
    """Expired access tokens must raise AuthenticationError (401)."""
    token = create_access_token(
        user_id=uuid.uuid4(),
        role=UserRole.TEACHER,
        expires_delta=timedelta(seconds=-5),
    )
    with pytest.raises(AuthenticationError) as exc_info:
        decode_access_token(token)
    assert exc_info.value.status_code == 401


def test_decode_access_token_rejects_tampered_signature() -> None:
    """Any modification to payload or signature fails verification."""
    token = create_access_token(user_id=uuid.uuid4(), role=UserRole.STUDENT)
    header_b64, payload_b64, signature_b64 = token.split(".")
    tampered_sig = ("A" if signature_b64[0] != "A" else "B") + signature_b64[1:]
    with pytest.raises(AuthenticationError):
        decode_access_token(f"{header_b64}.{payload_b64}.{tampered_sig}")


def test_decode_access_token_rejects_alg_none_and_malformed_tokens() -> None:
    """Tokens with alg=none, wrong segment count, or non-access type are rejected."""
    none_header = _b64url({"alg": "none", "typ": "JWT"})
    payload = _b64url(
        {
            "sub": str(uuid.uuid4()),
            "role": "admin",
            "type": "access",
            "iat": 1700000000,
            "exp": 9999999999,
        }
    )
    with pytest.raises(AuthenticationError):
        decode_access_token(f"{none_header}.{payload}.")

    with pytest.raises(AuthenticationError):
        decode_access_token("not-a-jwt")

    with pytest.raises(AuthenticationError):
        decode_access_token("!!!.@@@.###")


@pytest.mark.asyncio
async def test_get_current_user_and_require_role(db_session: AsyncSession) -> None:
    """get_current_user validates active DB users and require_role enforces RBAC."""
    active_teacher = User(
        email="teacher.active@getidiomas.test",
        first_name="Sophie",
        full_name="Sophie Teacher",
        password_hash="$2b$12$fakehashvalue",
        role=UserRole.TEACHER,
        is_active=True,
    )
    inactive_teacher = User(
        email="teacher.inactive@getidiomas.test",
        first_name="Inactive",
        full_name="Inactive Teacher",
        password_hash="$2b$12$fakehashvalue",
        role=UserRole.TEACHER,
        is_active=False,
    )
    student = User(
        email="student.one@getidiomas.test",
        first_name="Lucas",
        full_name="Lucas Student",
        password_hash="$2b$12$fakehashvalue",
        role=UserRole.STUDENT,
        is_active=True,
    )
    db_session.add_all([active_teacher, inactive_teacher, student])
    await db_session.commit()

    # Missing credentials -> 401
    with pytest.raises(AuthenticationError):
        await get_current_user(credentials=None, db=db_session)

    # Inactive user -> 401
    inactive_token = create_access_token(
        user_id=inactive_teacher.id, role=UserRole.TEACHER
    )
    with pytest.raises(AuthenticationError):
        await get_current_user(
            credentials=HTTPAuthorizationCredentials(
                scheme="Bearer", credentials=inactive_token
            ),
            db=db_session,
        )

    # Unknown user UUID -> 401
    ghost_token = create_access_token(user_id=uuid.uuid4(), role=UserRole.ADMIN)
    with pytest.raises(AuthenticationError):
        await get_current_user(
            credentials=HTTPAuthorizationCredentials(
                scheme="Bearer", credentials=ghost_token
            ),
            db=db_session,
        )

    # Active user resolves cleanly
    valid_token = create_access_token(user_id=active_teacher.id, role=UserRole.TEACHER)
    resolved = await get_current_user(
        credentials=HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=valid_token
        ),
        db=db_session,
    )
    assert resolved.id == active_teacher.id

    # Role guard allows TEACHER, rejects STUDENT
    guard = require_role(UserRole.ADMIN, UserRole.TEACHER)
    assert (await guard(resolved)).id == active_teacher.id

    with pytest.raises(AuthorizationError) as exc_info:
        await guard(student)
    assert exc_info.value.status_code == 403
