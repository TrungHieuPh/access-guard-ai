"""Maps domain exceptions to HTTP status codes. The only place that knows about both."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import (
    AgentDisabledError,
    DomainError,
    InvalidStateTransitionError,
    NotFoundError,
    PermissionDeniedError,
    PolicyStoreError,
    SodConflictBlockedError,
    StaleRevisionError,
)

# Keyed by the exact class; the handler receives any Exception, so the key type is the wider one.
_STATUS_BY_ERROR: dict[type[Exception], int] = {
    NotFoundError: 404,
    PermissionDeniedError: 403,
    InvalidStateTransitionError: 409,
    SodConflictBlockedError: 409,
    AgentDisabledError: 409,
    StaleRevisionError: 409,
    PolicyStoreError: 500,
}


async def _handle_domain_error(_: Request, error: Exception) -> JSONResponse:
    status_code = _STATUS_BY_ERROR.get(type(error), 400)
    return JSONResponse(status_code=status_code, content={"detail": str(error)})


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _handle_domain_error)
