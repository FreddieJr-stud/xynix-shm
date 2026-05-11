"""
API Dependencies

Database connection pool and shared dependencies for FastAPI.
"""

import os
import logging
from typing import AsyncGenerator
from contextlib import asynccontextmanager

import asyncpg
from fastapi import Depends

logger = logging.getLogger(__name__)


# Database configuration
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://shm_admin:change-me-postgres-password@timescaledb:5432/shm_platform"
)


# Global connection pool
_pool: asyncpg.Pool = None


async def init_db_pool() -> None:
    """Initialize the database connection pool."""
    global _pool
    if _pool is None:
        try:
            _pool = await asyncpg.create_pool(
                DATABASE_URL,
                min_size=5,
                max_size=20,
                command_timeout=60,
            )
            logger.info("Database connection pool initialized")
        except Exception as e:
            logger.error(f"Failed to initialize database pool: {e}")
            raise


async def close_db_pool() -> None:
    """Close the database connection pool."""
    global _pool
    if _pool:
        await _pool.close()
        _pool = None
        logger.info("Database connection pool closed")


async def get_db() -> AsyncGenerator[asyncpg.Connection, None]:
    """
    Get a database connection from the pool.

    Yields:
        Database connection
    """
    global _pool
    if _pool is None:
        await init_db_pool()

    async with _pool.acquire() as connection:
        yield connection


class QueryParams:
    """Common query parameters."""

    def __init__(
        self,
        page: int = 1,
        page_size: int = 50,
        sort_by: str = None,
        sort_order: str = "desc",
    ):
        self.page = max(1, page)
        self.page_size = min(max(1, page_size), 100)  # Max 100 per page
        self.sort_by = sort_by
        self.sort_order = sort_order.lower() if sort_order else "desc"
        self.offset = (self.page - 1) * self.page_size


class TimeRangeParams:
    """Time range query parameters."""

    def __init__(
        self,
        start: str = None,
        end: str = None,
        interval: str = None,
    ):
        from datetime import datetime, timedelta

        # Default to last 24 hours
        self.end = datetime.fromisoformat(end) if end else datetime.utcnow()
        self.start = (
            datetime.fromisoformat(start) if start
            else self.end - timedelta(hours=24)
        )
        self.interval = interval  # e.g., "1h", "1d"


async def check_database_health() -> bool:
    """Check if database is healthy."""
    global _pool
    try:
        if _pool is None:
            await init_db_pool()
        async with _pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        return True
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return False
