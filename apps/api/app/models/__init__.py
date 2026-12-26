"""SQLAlchemy ORM models. Importing this package registers every table on Base.metadata (Alembic relies on it)."""

from app.models import tables

__all__ = ["tables"]
