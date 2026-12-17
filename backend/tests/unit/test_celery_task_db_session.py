"""Regression tests for loop-isolated Celery task database sessions."""

from __future__ import annotations

import asyncio

import pytest
from sqlalchemy import text

from app.core.config import settings
from app.core.database import task_db_session


def test_task_db_session_works_across_multiple_asyncio_run_loops(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sequential asyncio.run() calls (as in Celery workers) must not share pooled connections."""
    monkeypatch.setattr(settings, "DATABASE_URL", "sqlite+aiosqlite:///:memory:")

    async def _query_one() -> int:
        async with task_db_session() as session:
            res = await session.execute(text("SELECT 1"))
            return int(res.scalar_one())

    assert asyncio.run(_query_one()) == 1
    assert asyncio.run(_query_one()) == 1
    assert asyncio.run(_query_one()) == 1
