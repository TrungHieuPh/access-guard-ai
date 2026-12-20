"""Maps domain exceptions to HTTP status codes. The only place that knows about both."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import (
    DomainError,
    InvalidStateTransitionError,
    NotFoundError,
    PermissionDeniedError,
    SodConflictBlockedError,
)

_STATUS_BY_ERROR: dict[type[DomainError], int] = {
    NotFoundError: 404,
    PermissionDeniedError: 403,
    InvalidStateTransitionError: 409,
    SodConflictBlockedError: 409,
}


async def _handle_domain_error(_: Request, error: Exception) -> JSONResponse:
    status_code = _STATUS_BY_ERROR.get(type(error), 400)
    return JSONResponse(status_code=status_code, content={"detail": str(error)})


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _handle_domain_error)
