import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 1. Custom exceptions (raised by the services)
# ---------------------------------------------------------------------------
class AppException(Exception):
    """Parent of every error of the application."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    headers: dict[str, str] | None = None  # ← NOUVEAU : extra HTTP headers (none by default)

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundException(AppException):
    """The requested element does not exist -> 404."""

    status_code = status.HTTP_404_NOT_FOUND

    def __init__(self, resource: str, resource_id: int) -> None:
        super().__init__(f"{resource} avec l'id {resource_id} introuvable.")


class BusinessRuleException(AppException):
    """A business rule of the brief is not respected -> 409."""

    status_code = status.HTTP_409_CONFLICT


class ServiceUnavailableException(AppException):
    """An external service (the LLM) does not answer -> 503."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE


class UnauthorizedException(AppException):  # ← NOUVEAU
    """The user is not authenticated (no token, invalid or expired token) -> 401."""

    status_code = status.HTTP_401_UNAUTHORIZED
    headers = {"WWW-Authenticate": "Bearer"}


class ForbiddenException(AppException):  # ← NOUVEAU
    """The user is authenticated but is not allowed to do this -> 403."""

    status_code = status.HTTP_403_FORBIDDEN


# ---------------------------------------------------------------------------
# 2. Global handler (turns an exception into an HTTP response)
# ---------------------------------------------------------------------------
async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """Called automatically by FastAPI when an AppException is raised."""
    logger.warning("%s %s -> %s: %s", request.method, request.url.path, exc.status_code, exc.message)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message},
        headers=exc.headers,  # ← NOUVEAU : sends WWW-Authenticate for 401
    )


async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
    """Called when PostgreSQL refuses an operation that would break a link between tables.

    Example: deleting a zone that still has drivers or parcels -> 409 instead of 500.
    """
    logger.warning("%s %s -> 409: integrity error (%s)", request.method, request.url.path, exc.orig)
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": "Opération impossible : cet élément est lié à d'autres données."},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the global handlers to the application (called in main.py)."""
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(IntegrityError, integrity_error_handler)