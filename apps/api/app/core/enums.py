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


class AlertStatus(StrEnum):
    OPEN = "OPEN"
    REMEDIATING = "REMEDIATING"
    RESOLVED = "RESOLVED"


class AuditAction(StrEnum):
    CREATE_REQUEST = "CREATE_REQUEST"
    RUN_DRY_RUN = "RUN_DRY_RUN"
    SUBMIT_FOR_APPROVAL = "SUBMIT_FOR_APPROVAL"
    EXECUTE = "EXECUTE"
    REJECT = "REJECT"
    ROLLBACK = "ROLLBACK"
    DRIFT_SCAN = "DRIFT_SCAN"
    REMEDIATE_ALERT = "REMEDIATE_ALERT"
    RUN_AGENT = "RUN_AGENT"
    RESOLVE_AGENT_ITEM = "RESOLVE_AGENT_ITEM"
    UPDATE_AGENT = "UPDATE_AGENT"
    SAVE_POLICY_DRAFT = "SAVE_POLICY_DRAFT"
    DISCARD_POLICY_DRAFT = "DISCARD_POLICY_DRAFT"
    RESTORE_POLICY = "RESTORE_POLICY"
    SUBMIT_POLICY = "SUBMIT_POLICY"
    WITHDRAW_POLICY = "WITHDRAW_POLICY"
    APPROVE_POLICY = "APPROVE_POLICY"
    REJECT_POLICY = "REJECT_POLICY"


class AuditOutcome(StrEnum):
    SUCCEEDED = "SUCCEEDED"
    DENIED = "DENIED"
    FAILED = "FAILED"


class AgentToolName(StrEnum):
    """Every tool the agent can be given. All of them only read; there is no tool that changes a system."""

    FIND_EMPLOYEE = "find_employee"
    LIST_JOB_ROLES = "list_job_roles"
    SIMULATE_CHANGE = "simulate_change"
    GET_EMPLOYEE_ACCESS = "get_employee_access"
    GET_ROLE_BASELINE = "get_role_baseline"
    READ_POLICY = "read_policy"
    SEARCH_POLICY = "search_policy"


class AgentEngine(StrEnum):
    LLM = "LLM"
    RULE_BASED = "RULE_BASED"


class AgentOutcome(StrEnum):
    DRAFT_CREATED = "DRAFT_CREATED"
    PROPOSED = "PROPOSED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    BLOCKED = "BLOCKED"
    NO_CHANGE = "NO_CHANGE"
    """Only named in the message, for example as the recipient of a handover."""


class ClarificationCode(StrEnum):
    """Why the agent could not propose anything. The frontend translates each code."""

    REQUEST_TYPE_UNCLEAR = "REQUEST_TYPE_UNCLEAR"
    EMPLOYEE_NOT_FOUND = "EMPLOYEE_NOT_FOUND"
    EMPLOYEE_AMBIGUOUS = "EMPLOYEE_AMBIGUOUS"
    EMPLOYEE_MISMATCH = "EMPLOYEE_MISMATCH"
    EMPLOYEE_TERMINATED = "EMPLOYEE_TERMINATED"
    ROLE_UNCLEAR = "ROLE_UNCLEAR"
    TOO_MANY_PEOPLE = "TOO_MANY_PEOPLE"
    CHECK_FAILED = "CHECK_FAILED"
    QUESTION = "QUESTION"


class PolicyVersionStatus(StrEnum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    REJECTED = "REJECTED"
    DISCARDED = "DISCARDED"


class PolicyEvent(StrEnum):
    """What happens to a version of the rules; app/services/policy/state_machine.py maps each to the next status."""

    EDIT = "EDIT"
    SUBMIT = "SUBMIT"
    WITHDRAW = "WITHDRAW"
    DISCARD = "DISCARD"
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    SUPERSEDE = "SUPERSEDE"


class PolicySection(StrEnum):
    SOD_RULE = "SOD_RULE"
    ROLE_BASELINE = "ROLE_BASELINE"
    HIGH_RISK = "HIGH_RISK"


class PolicyChangeKind(StrEnum):
    ADDED = "ADDED"
    UPDATED = "UPDATED"
    ENABLED = "ENABLED"
    DISABLED = "DISABLED"
    REMOVED = "REMOVED"


class PolicyDocument(StrEnum):
    SOD_RULES = "sod-rules.md"
    ROLE_ACCESS = "role-access.md"
    OFFBOARDING_CHECKLIST = "offboarding-checklist.md"


class PolicySearchMethod(StrEnum):
    """How a policy passage was found: by meaning (pgvector) or, without embeddings, by the words it contains."""

    EMBEDDING = "EMBEDDING"
    KEYWORD = "KEYWORD"


class StorageBackend(StrEnum):
    """Where the API keeps its data. MEMORY resets on restart and suits tests and quick demos."""

    MEMORY = "memory"
    POSTGRES = "postgres"
