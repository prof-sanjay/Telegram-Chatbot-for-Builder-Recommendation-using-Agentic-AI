"""FastAPI dependency injection helpers."""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.database import get_session as _get_session


async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async DB session per request."""
    async with _get_session() as session:
        yield session


def settings() -> Settings:
    return get_settings()
