"""PostgreSQL tables behind the SQL repositories.

Each aggregate keeps its full Pydantic schema in `document` (JSONB), and copies into real columns only what the
queries filter, sort or join on. `position` is the insertion order, which every "oldest/newest first" list uses;
an upsert never changes it, as an in-memory dict keeps a replaced key in place. `search_key` holds the normalised
text the list search matches (see repositories/paging.py), behind a trigram index.
"""

from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Sequence,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.enums import PolicyDocument, PolicyVersionStatus
from app.core.identifiers import FIRST_ALERT_NUMBER, FIRST_REQUEST_NUMBER, FIRST_RUN_NUMBER

ID_LENGTH = 32
ENUM_LENGTH = 32
NAME_LENGTH = 255
HASH_LENGTH = 64

ACCESS_REQUEST_NUMBERS = Sequence("access_request_number_seq", start=FIRST_REQUEST_NUMBER, metadata=Base.metadata)
DRIFT_ALERT_NUMBERS = Sequence("drift_alert_number_seq", start=FIRST_ALERT_NUMBER, metadata=Base.metadata)
AGENT_RUN_NUMBERS = Sequence("agent_run_number_seq", start=FIRST_RUN_NUMBER, metadata=Base.metadata)

Document = dict[str, Any]


def _search_index(table_name: str) -> Index:
    return Index(
        f"ix_{table_name}_search_key_trgm",
        "search_key",
        postgresql_using="gin",
        postgresql_ops={"search_key": "gin_trgm_ops"},
    )


def _position() -> Mapped[int]:
    return mapped_column(BigInteger, Identity(), unique=True, nullable=False)


class EmployeeRow(Base):
    __tablename__ = "employees"
    __table_args__ = (_search_index(__tablename__),)

    id: Mapped[str] = mapped_column(String(ID_LENGTH), primary_key=True)
    position: Mapped[int] = _position()
    full_name: Mapped[str] = mapped_column(String(NAME_LENGTH))
    email: Mapped[str] = mapped_column(String(NAME_LENGTH))
    department: Mapped[str] = mapped_column(String(NAME_LENGTH))
    title: Mapped[str] = mapped_column(String(NAME_LENGTH))
    status: Mapped[str] = mapped_column(String(ENUM_LENGTH))
    search_key: Mapped[str] = mapped_column(Text)


class OwnedAssetRow(Base):
    __tablename__ = "owned_assets"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    system: Mapped[str] = mapped_column(String(ENUM_LENGTH))
    kind: Mapped[str] = mapped_column(String(ENUM_LENGTH))
    name: Mapped[str] = mapped_column(String(NAME_LENGTH))
    detail: Mapped[str | None] = mapped_column(Text)


class AccessRequestRow(Base):
    __tablename__ = "access_requests"
    __table_args__ = (_search_index(__tablename__),)

    id: Mapped[str] = mapped_column(String(ID_LENGTH), primary_key=True)
    position: Mapped[int] = _position()
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    status: Mapped[str] = mapped_column(String(ENUM_LENGTH), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    document: Mapped[Document] = mapped_column(JSONB)
    search_key: Mapped[str] = mapped_column(Text)


class ExecutionSnapshotRow(Base):
    __tablename__ = "execution_snapshots"

    request_id: Mapped[str] = mapped_column(ForeignKey("access_requests.id"), primary_key=True)
    document: Mapped[Document] = mapped_column(JSONB)


class DriftAlertRow(Base):
    __tablename__ = "drift_alerts"
    __table_args__ = (_search_index(__tablename__),)

    id: Mapped[str] = mapped_column(String(ID_LENGTH), primary_key=True)
    position: Mapped[int] = _position()
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    kind: Mapped[str] = mapped_column(String(ENUM_LENGTH))
    severity: Mapped[str] = mapped_column(String(ENUM_LENGTH))
    is_open: Mapped[bool] = mapped_column(index=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    document: Mapped[Document] = mapped_column(JSONB)
    search_key: Mapped[str] = mapped_column(Text)


class AuditLogRow(Base):
    """Append-only. `prev_hash` is unique, so two writers racing for the same tail fail instead of forking the chain."""

    __tablename__ = "audit_logs"
    __table_args__ = (_search_index(__tablename__),)

    position: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    id: Mapped[str] = mapped_column(String(ID_LENGTH), unique=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor: Mapped[str] = mapped_column(String(NAME_LENGTH))
    actor_role: Mapped[str] = mapped_column(String(ENUM_LENGTH))
    action: Mapped[str] = mapped_column(String(NAME_LENGTH))
    request_id: Mapped[str | None] = mapped_column(String(ID_LENGTH), index=True)
    detail: Mapped[str] = mapped_column(Text)
    prev_hash: Mapped[str] = mapped_column(String(HASH_LENGTH), unique=True)
    hash: Mapped[str] = mapped_column(String(HASH_LENGTH), unique=True)
    search_key: Mapped[str] = mapped_column(Text)


class AgentConfigurationRow(Base):
    """A single row: the company has one access agent."""

    __tablename__ = "agent_configurations"

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    document: Mapped[Document] = mapped_column(JSONB)


class AgentRunRow(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (_search_index(__tablename__),)

    id: Mapped[str] = mapped_column(String(ID_LENGTH), primary_key=True)
    position: Mapped[int] = _position()
    created_by_id: Mapped[str] = mapped_column(String(ID_LENGTH), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    document: Mapped[Document] = mapped_column(JSONB)
    search_key: Mapped[str] = mapped_column(Text)


class PolicyVersionRow(Base):
    """At most one ACTIVE row, enforced by a partial unique index."""

    __tablename__ = "policy_versions"
    __table_args__ = (
        Index(
            "uq_policy_versions_one_active",
            "status",
            unique=True,
            postgresql_where=text(f"status = '{PolicyVersionStatus.ACTIVE.value}'"),
        ),
    )

    number: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    status: Mapped[str] = mapped_column(String(ENUM_LENGTH))
    document: Mapped[Document] = mapped_column(JSONB)


class PolicyPassageRow(Base):
    """The policy documents cut into passages for the policy search; rebuilt as a whole when its fingerprint is stale.

    `embedding` has no fixed dimension, so another embedding model needs no migration. Without one, no ANN index:
    the few dozen passages are scanned exactly, which is faster than an index at this size.
    """

    __tablename__ = "policy_passages"
    __table_args__ = (_search_index(__tablename__),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(HASH_LENGTH))
    document: Mapped[PolicyDocument] = mapped_column(String(NAME_LENGTH))
    heading: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    search_key: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(), nullable=True)
