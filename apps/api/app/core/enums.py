"""Domain enums shared by every layer. No magic strings for statuses, roles or systems."""

from enum import StrEnum


class Role(StrEnum):
    HR_MANAGER = "HR_MANAGER"
    IT_ADMIN = "IT_ADMIN"


class EmployeeStatus(StrEnum):
    ACTIVE = "ACTIVE"
    TERMINATED = "TERMINATED"


class SystemType(StrEnum):
    GOOGLE_WORKSPACE = "GOOGLE_WORKSPACE"
    GITHUB = "GITHUB"
    JIRA = "JIRA"
    ERP = "ERP"


class RequestType(StrEnum):
    ONBOARDING = "ONBOARDING"
    INTERNAL_TRANSFER = "INTERNAL_TRANSFER"
    OFFBOARDING = "OFFBOARDING"


class RequestStatus(StrEnum):
    DRAFT = "DRAFT"
    DRY_RUN = "DRY_RUN"
    PENDING_HITL = "PENDING_HITL"
    EXECUTED = "EXECUTED"
    REJECTED = "REJECTED"
    ROLLED_BACK = "ROLLED_BACK"


class RequestEvent(StrEnum):
    """What a user does to a request; the state machine maps each to the next status."""

    RUN_DRY_RUN = "RUN_DRY_RUN"
    SUBMIT_FOR_APPROVAL = "SUBMIT_FOR_APPROVAL"
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    ROLLBACK = "ROLLBACK"


class ChangeAction(StrEnum):
    ADD = "ADD"
    KEEP = "KEEP"
    REVOKE = "REVOKE"


class Severity(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ImpactKind(StrEnum):
    REPO = "REPO"
    PULL_REQUEST = "PULL_REQUEST"
    TICKET = "TICKET"
    DRIVE = "DRIVE"
    CALENDAR = "CALENDAR"
    ERP_DOCUMENT = "ERP_DOCUMENT"


class DriftKind(StrEnum):
    GHOST_ACCOUNT = "GHOST_ACCOUNT"
    EXCESS_ACCESS = "EXCESS_ACCESS"


class AuditAction(StrEnum):
    CREATE_REQUEST = "CREATE_REQUEST"
    RUN_DRY_RUN = "RUN_DRY_RUN"
    SUBMIT_FOR_APPROVAL = "SUBMIT_FOR_APPROVAL"
    EXECUTE = "EXECUTE"
    REJECT = "REJECT"
    ROLLBACK = "ROLLBACK"


class AuditOutcome(StrEnum):
    SUCCEEDED = "SUCCEEDED"
    DENIED = "DENIED"
    FAILED = "FAILED"
