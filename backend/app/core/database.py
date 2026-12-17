from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import settings

engine: AsyncEngine = create_async_engine(
    settings.async_database_url,
    echo=settings.DB_ECHO,
    future=True,
    pool_pre_ping=True,
)

AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Dependency provider yielding an asynchronous SQLAlchemy session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


@asynccontextmanager
async def task_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield a loop-isolated AsyncSession backed by a NullPool engine for Celery tasks.

    Celery tasks invoke ``asyncio.run()``, creating and closing a new event loop per
    task. Reusing the global pooled ``AsyncEngine`` across distinct event loops causes
    asyncpg ``Future attached to a different loop`` errors on subsequent tasks.
    """
    task_engine = create_async_engine(
        settings.async_database_url,
        echo=settings.DB_ECHO,
        future=True,
        poolclass=NullPool,
    )
    session_factory = async_sessionmaker(
        bind=task_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    try:
        async with session_factory() as session:
            yield session
    finally:
        await task_engine.dispose()
