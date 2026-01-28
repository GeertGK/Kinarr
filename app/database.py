"""Database configuration and session management."""

import logging
import os
from collections.abc import AsyncGenerator
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def _ensure_data_dir():
    """Ensure data directory exists and is writable."""
    data_dir = Path(settings.data_dir)

    try:
        # Create directory if it doesn't exist
        data_dir.mkdir(parents=True, exist_ok=True)

        # Test if directory is writable
        test_file = data_dir / ".write_test"
        test_file.touch()
        test_file.unlink()

        logger.info(f"Data directory ready: {data_dir}")
    except PermissionError as e:
        logger.error(f"Permission denied for data directory {data_dir}: {e}")
        logger.error("Please ensure the data directory is writable by the application user")
        raise
    except Exception as e:
        logger.error(f"Failed to initialize data directory {data_dir}: {e}")
        raise


# Ensure data directory exists before creating engine
_ensure_data_dir()

# Create async engine
engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
)

# Session factory
async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Base class for all database models."""

    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for getting database sessions."""
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    """Initialize database tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    """Close database connections."""
    await engine.dispose()
