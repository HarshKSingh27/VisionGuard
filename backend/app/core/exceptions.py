import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)


class VisionGuardException(Exception):
    """Base application exception for VisionGuard."""

    def __init__(
        self,
        message: str = "An internal error occurred",
        status_code: int = 500,
        error_code: str = "INTERNAL_ERROR",
        details: Any = None,
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details
        super().__init__(message)


class AuthenticationError(VisionGuardException):
    """Raised when authentication fails or credentials are invalid."""

    def __init__(
        self,
        message: str = "Authentication required",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=401,
            error_code="AUTHENTICATION_ERROR",
            details=details,
        )


class AuthorizationError(VisionGuardException):
    """Raised when an authenticated user lacks permission for a resource."""

    def __init__(
        self,
        message: str = "You do not have permission to access this resource",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=403,
            error_code="AUTHORIZATION_ERROR",
            details=details,
        )


class NotFoundError(VisionGuardException):
    """Raised when a requested resource cannot be found."""

    def __init__(
        self,
        message: str = "Resource not found",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=404,
            error_code="NOT_FOUND",
            details=details,
        )


class ValidationError(VisionGuardException):
    """Raised when domain or input validation fails."""

    def __init__(
        self,
        message: str = "Validation failed",
        status_code: int = 400,
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status_code,
            error_code="VALIDATION_ERROR",
            details=details,
        )


class ModelNotLoadedError(VisionGuardException):
    """Raised when inference is requested while the ML model is unavailable."""

    def __init__(
        self,
        message: str = "Detection model is not loaded",
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=503,
            error_code="MODEL_NOT_LOADED",
            details=details,
        )


class FileProcessingError(VisionGuardException):
    """Raised when reading, validating, or saving an uploaded file fails."""

    def __init__(
        self,
        message: str = "Failed to process uploaded file",
        status_code: int = 400,
        details: Any = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status_code,
            error_code="FILE_PROCESSING_ERROR",
            details=details,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Register custom and global exception handlers on the FastAPI application."""

    @app.exception_handler(VisionGuardException)
    async def visionguard_exception_handler(
        request: Request, exc: VisionGuardException
    ) -> JSONResponse:
        content: dict[str, Any] = {
            "detail": exc.message,
            "error_code": exc.error_code,
        }
        if exc.details is not None:
            content["details"] = exc.details
        return JSONResponse(status_code=exc.status_code, content=content)

    @app.exception_handler(RequestValidationError)
    async def request_validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Request validation failed",
                "error_code": "REQUEST_VALIDATION_ERROR",
                "details": exc.errors(),
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(
        request: Request, exc: SQLAlchemyError
    ) -> JSONResponse:
        logger.exception("Database error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "A database error occurred",
                "error_code": "DATABASE_ERROR",
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An unexpected internal server error occurred",
                "error_code": "INTERNAL_SERVER_ERROR",
            },
        )
