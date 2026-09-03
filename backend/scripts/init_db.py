"""Database initialisation script.

Creates all tables defined in app.models.properties and seeds builder rows.
Run this once after `docker compose up`:

    docker compose exec backend python scripts/init_db.py

Or via Makefile:

    make init-db
"""

import asyncio
import logging
import sys

import structlog
from sqlalchemy import text

# Make sure the app package is importable when running as a script
sys.path.insert(0, "/app")

from app.config import get_settings
from app.database import get_engine, get_session
from app.models.properties import Base, Builder

log = structlog.get_logger(__name__)


BUILDERS_SEED = [
    {
        "slug": "brigade",
        "name": "Brigade Group",
        "website_url": "https://www.brigadegroup.com",
        "city": "Bengaluru",
        "rera_registered": True,
        "reputation_score": 4.5,
    },
    {
        "slug": "prestige",
        "name": "Prestige Group",
        "website_url": "https://www.prestigeconstructions.com",
        "city": "Bengaluru",
        "rera_registered": True,
        "reputation_score": 4.6,
    },
    {
        "slug": "sobha",
        "name": "Sobha Limited",
        "website_url": "https://www.sobha.com",
        "city": "Bengaluru",
        "rera_registered": True,
        "reputation_score": 4.7,
    },
    {
        "slug": "confident",
        "name": "Confident Group",
        "website_url": "https://www.confidentgroup.com",
        "city": "Bengaluru",
        "rera_registered": True,
        "reputation_score": 4.0,
    },
    {
        "slug": "provident",
        "name": "Provident Housing",
        "website_url": "https://www.providenthousing.com",
        "city": "Bengaluru",
        "rera_registered": True,
        "reputation_score": 4.1,
    },
]


async def create_tables() -> None:
    engine = get_engine()
    log.info("init_db.creating_tables")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        # Create pgvector HNSW index on embeddings (much faster than IVFFlat for <1M rows)
        await conn.execute(
            text(
                """
                CREATE INDEX IF NOT EXISTS idx_embeddings_hnsw
                ON project_embeddings
                USING hnsw (embedding vector_cosine_ops)
                WITH (m = 16, ef_construction = 64);
                """
            )
        )
    log.info("init_db.tables_created")


async def seed_builders() -> None:
    log.info("init_db.seeding_builders")
    async with get_session() as session:
        from sqlalchemy import select
        for seed in BUILDERS_SEED:
            result = await session.execute(
                select(Builder).where(Builder.slug == seed["slug"])
            )
            if not result.scalar_one_or_none():
                session.add(Builder(**seed))
                log.info("init_db.builder_inserted", slug=seed["slug"])
            else:
                log.info("init_db.builder_exists", slug=seed["slug"])
    log.info("init_db.seeding_done")


async def main() -> None:
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.dev.ConsoleRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
    )
    logging.basicConfig(stream=sys.stdout, level=logging.INFO)

    settings = get_settings()
    log.info("init_db.start", db=settings.database_url.split("@")[-1])

    await create_tables()
    await seed_builders()

    log.info("init_db.complete", message="Database is ready. Run 'make scrape-brigade' next.")


if __name__ == "__main__":
    asyncio.run(main())
