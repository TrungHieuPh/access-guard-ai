"""Drops and re-creates every table of a throwaway database: `python -m scripts.reset_database <database_url>`.

Used before an E2E run on PostgreSQL, so every run starts from the seed data like the in-memory store does.
Only databases whose name marks them as disposable are accepted, so a dev or prod database is never wiped by mistake.
"""

import argparse
import sys
from argparse import Namespace
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url

DISPOSABLE_NAME_MARKERS = ("test", "e2e")
ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"
FIRST_REVISION = "base"
LATEST_REVISION = "head"


def is_disposable(database_url: str) -> bool:
    database_name = (make_url(database_url).database or "").lower()
    return any(marker in database_name for marker in DISPOSABLE_NAME_MARKERS)


def reset_database(database_url: str) -> None:
    config = Config(str(ALEMBIC_INI))
    # Same as `alembic -x database_url=...`: migrations/env.py reads it instead of DATABASE_URL.
    config.cmd_opts = Namespace(x=[f"database_url={database_url}"])
    command.downgrade(config, FIRST_REVISION)
    command.upgrade(config, LATEST_REVISION)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database_url", help="e.g. postgresql+asyncpg://itops:itops@localhost:5433/itops_test")
    database_url = parser.parse_args().database_url
    if not is_disposable(database_url):
        print(f"Refusing to reset: the database name must contain one of {DISPOSABLE_NAME_MARKERS}.", file=sys.stderr)
        return 1
    reset_database(database_url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
