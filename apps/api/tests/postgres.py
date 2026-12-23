"""Running the suite against PostgreSQL: set TEST_DATABASE_URL to a migrated database the tests may wipe.

    TEST_DATABASE_URL=postgresql+asyncpg://itops:itops@localhost:5433/itops_test pytest

Without it every test uses the in-memory stores.
"""

import os
from pathlib import Path

from sqlalchemy import text

from app.core.config import Settings
from app.core.database import Base, build_engine
from app.core.enums import StorageBackend
from app.models.tables import ACCESS_REQUEST_NUMBERS, AGENT_RUN_NUMBERS, DRIFT_ALERT_NUMBERS

TEST_DATABASE_URL_VARIABLE = "TEST_DATABASE_URL"
ID_SEQUENCES = (ACCESS_REQUEST_NUMBERS, DRIFT_ALERT_NUMBERS, AGENT_RUN_NUMBERS)


def get_test_database_url() -> str | None:
    return os.environ.get(TEST_DATABASE_URL_VARIABLE) or None


def build_test_settings(policy_store_dir: Path) -> Settings:
    """Offline (no LLM key), on PostgreSQL when TEST_DATABASE_URL is set. A "restart" must reuse these settings.

    The store is always set here, so a STORAGE_BACKEND in the developer's .env never decides where the tests run.
    """
    settings = Settings(openai_api_key=None, policy_store_dir=policy_store_dir, storage_backend=StorageBackend.MEMORY)
    database_url = get_test_database_url()
    if database_url is None:
        return settings
    # TestClient runs the app on its own event loop: pooled connections must not cross loops.
    return settings.model_copy(
        update={
            "storage_backend": StorageBackend.POSTGRES,
            "database_url": database_url,
            "database_pool_enabled": False,
        }
    )


async def wipe_database(settings: Settings) -> None:
    """Every table empty and every id sequence back at its start, as a fresh in-memory store."""
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    engine = build_engine(settings)
    try:
        async with engine.begin() as connection:
            await connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
            for sequence in ID_SEQUENCES:
                await connection.execute(text(f"ALTER SEQUENCE {sequence.name} RESTART"))
    finally:
        await engine.dispose()
