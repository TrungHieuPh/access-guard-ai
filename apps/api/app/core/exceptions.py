"""Domain exceptions. The API layer (app/api/errors.py) maps them to HTTP status codes."""


class DomainError(Exception):
    """Base class: every business-rule failure raises a subclass with a readable message."""


class InvalidRequestError(DomainError):
    """The request payload breaks a business rule (e.g. onboarding without a target role)."""


class NotFoundError(DomainError):
    pass


class PermissionDeniedError(DomainError):
    pass


class InvalidStateTransitionError(DomainError):
    pass


class AgentDisabledError(DomainError):
    pass


class StaleRevisionError(DomainError):
    """The caller acted on something that changed after they read it."""


class PolicyStoreError(DomainError):
    """The stored rule versions cannot be read or written."""


class SodConflictBlockedError(DomainError):
    """Raised when a CRITICAL SoD violation blocks execution, even for IT_ADMIN."""
