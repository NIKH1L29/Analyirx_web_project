"""
Custom exceptions are used here, AppError is used instead of raising directly HTTPException from FastAPI. This allows us to have a consistent error handling mechanism across the application, and we can easily map these custom exceptions to appropriate HTTP status codes and messages in our exception handlers.
"""

from typing import Any


class AppError(Exception):
    """Base class for all application-level errors."""

    status_code: int = 500
    detail: str = "An unexpected error occurred."

    def __init__(self, detail: str | None = None, **context: Any) -> None:
        self.detail = detail or self.__class__.detail
        self.context = context
        super().__init__(self.detail)


class NotFoundError(AppError):
    status_code = 404
    detail = "Resource not found."


class ValidationError(AppError):
    status_code = 422
    detail = "Invalid request data."


class ExternalServiceError(AppError):
    status_code = 502
    detail = "An upstream service failed."


class DatabaseError(AppError):
    status_code = 503
    detail = "Database operation failed."
