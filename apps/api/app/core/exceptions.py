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


class SodConflictBlockedError(DomainError):
    """Raised when a CRITICAL SoD violation blocks execution, even for IT_ADMIN."""
