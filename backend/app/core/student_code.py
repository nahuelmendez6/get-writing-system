"""Utilities for student access codes, parent initial passwords, and rate limiting."""

from __future__ import annotations

import re
import secrets
import time
import unicodedata
import uuid
from collections import defaultdict, deque

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.academic import User

STUDENT_CODE_ONLY_HASH = "!student_code_only"

_NON_ALNUM_RE = re.compile(r"[^A-Za-z0-9]+")

_PW_UPPER = "ABCDEFGHJKLMNPQRSTUVWXYZ"
_PW_LOWER = "abcdefghijkmnpqrstuvwxyz"
_PW_DIGITS = "23456789"
_PW_ALPHABET = _PW_UPPER + _PW_LOWER + _PW_DIGITS


def generate_initial_password(length: int = 10) -> str:
    """Generate a cryptographically secure, readable initial password.

    Excludes visually ambiguous characters (0/O/o/1/l/I) and guarantees
    uppercase letters, lowercase letters, and digits.
    """
    target_length = max(length, 8)
    rng = secrets.SystemRandom()
    chars: list[str] = [
        secrets.choice(_PW_UPPER),
        secrets.choice(_PW_UPPER),
        secrets.choice(_PW_LOWER),
        secrets.choice(_PW_LOWER),
        secrets.choice(_PW_DIGITS),
        secrets.choice(_PW_DIGITS),
    ]
    chars.extend(secrets.choice(_PW_ALPHABET) for _ in range(target_length - len(chars)))
    rng.shuffle(chars)
    return "".join(chars)


def strip_diacritics(text: str) -> str:
    """Remove diacritical marks while preserving base ASCII characters."""
    normalized = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")


def normalize_student_access_code(raw_code: str) -> str:
    """Canonicalize a student access code (uppercase, trimmed, single dashes)."""
    cleaned = strip_diacritics(raw_code.strip()).upper()
    cleaned = re.sub(r"[\s_]+", "-", cleaned)
    cleaned = re.sub(r"[^A-Z0-9-]+", "", cleaned)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-")
    return cleaned


def extract_course_code_prefix(course_code: str | None) -> str:
    """Extract compact course prefix for student codes (e.g. 'GET3-MON-1740' -> 'GET3')."""
    if not course_code or not course_code.strip():
        return "ALU"
    first_segment = re.split(r"[\s-]+", course_code.strip())[0]
    compact = _NON_ALNUM_RE.sub("", strip_diacritics(first_segment)).upper()
    if not compact:
        return "ALU"
    return compact[:10]


def _extract_name_slug(first_name: str) -> str:
    tokens = strip_diacritics(first_name.strip()).split()
    base = tokens[0] if tokens else "ALUMNO"
    slug = _NON_ALNUM_RE.sub("", base).upper()[:10]
    return slug or "ALUMNO"


async def generate_unique_student_code(
    db: AsyncSession,
    *,
    first_name: str,
    course_code: str | None = None,
    exclude_user_id: uuid.UUID | None = None,
) -> str:
    """Generate a unique code like GET3-LUCAS-01 for a student."""
    prefix = extract_course_code_prefix(course_code)
    name_slug = _extract_name_slug(first_name)
    base_prefix = f"{prefix}-{name_slug}-"

    stmt = select(User.id, User.student_access_code).where(
        User.student_access_code.is_not(None),
        User.student_access_code.ilike(f"{base_prefix}%"),
    )
    rows = (await db.execute(stmt)).all()
    taken_codes = {
        code.upper()
        for uid, code in rows
        if code is not None and uid != exclude_user_id
    }

    for seq in range(1, 1000):
        candidate = f"{base_prefix}{seq:02d}"
        if candidate not in taken_codes:
            return candidate

    suffix = uuid.uuid4().hex[:4].upper()
    return f"{base_prefix}{suffix}"


def build_parent_initial_password(
    student_full_name: str,
    student_first_name: str | None = None,
) -> str:
    """Build automatic initial password for a parent from student's nombre+apellido.

    Normalizes diacritics, spaces, and punctuation to lowercase ASCII:
    e.g. 'Lucas Martín' -> 'lucasmartin'.
    """
    source = (student_full_name or "").strip()
    if not source and student_first_name:
        source = student_first_name.strip()
    normalized = _NON_ALNUM_RE.sub("", strip_diacritics(source)).lower()
    if len(normalized) < 4:
        fallback = _NON_ALNUM_RE.sub(
            "", strip_diacritics(student_first_name or "familia")
        ).lower()
        normalized = (normalized or fallback or "familia").ljust(4, "0")
    return normalized[:64]


class InMemoryRateLimiter:
    """Lightweight sliding-window IP rate limiter for student access code login."""

    def __init__(self, *, max_attempts: int = 25, window_seconds: int = 300) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(self, key: str) -> bool:
        """Return True if request is allowed, False if rate limit is exceeded."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._buckets[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_attempts:
            return False
        bucket.append(now)
        return True

    def reset(self) -> None:
        """Clear all tracked rate-limit buckets (used in tests)."""
        self._buckets.clear()


student_login_rate_limiter = InMemoryRateLimiter(max_attempts=30, window_seconds=300)
email_login_rate_limiter = InMemoryRateLimiter(max_attempts=60, window_seconds=300)
