"""Application exceptions and the consistent JSON error format.

Every error response has the shape::

    {"error": {"code": "MEAL_NOT_FOUND", "message": "...", "details": {...} | null}}
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

logger = logging.getLogger("nutrifeed.errors")


class AppError(Exception):
    status_code = 400
    code = "BAD_REQUEST"
    message = "The request could not be processed."

    def __init__(self, message: str | None = None, *, code: str | None = None,
                 details: dict[str, Any] | None = None, status_code: int | None = None):
        super().__init__(message or self.message)
        self.message = message or self.message
        self.code = code or self.code
        self.details = details
        if status_code is not None:
            self.status_code = status_code


class ValidationFailed(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"


class AuthenticationError(AppError):
    status_code = 401
    code = "NOT_AUTHENTICATED"
    message = "Authentication is required."


class InvalidCredentials(AuthenticationError):
    code = "INVALID_CREDENTIALS"
    message = "The email address or password is incorrect."


class TokenExpired(AuthenticationError):
    code = "TOKEN_EXPIRED"
    message = "The authentication token has expired."


class InvalidToken(AuthenticationError):
    code = "INVALID_TOKEN"
    message = "The authentication token is invalid."


class PermissionDenied(AppError):
    status_code = 403
    code = "FORBIDDEN"
    message = "You do not have permission to perform this action."


class NotFound(AppError):
    status_code = 404
    code = "NOT_FOUND"
    message = "The requested resource was not found."


class Conflict(AppError):
    status_code = 409
    code = "CONFLICT"


class InvalidImage(AppError):
    status_code = 422
    code = "INVALID_IMAGE"
    message = "The uploaded file is not a valid image."


class UnsupportedImageFormat(AppError):
    status_code = 415
    code = "UNSUPPORTED_IMAGE_FORMAT"
    message = "Only JPEG and PNG images are accepted."


class FileTooLarge(AppError):
    status_code = 413
    code = "FILE_TOO_LARGE"


class StorageError(AppError):
    status_code = 500
    code = "STORAGE_ERROR"
    message = "The file could not be stored. Please try again."


class ModelUnavailable(AppError):
    status_code = 503
    code = "MODEL_UNAVAILABLE"
    message = "The food recognition model is not available."


class RateLimited(AppError):
    status_code = 429
    code = "RATE_LIMITED"
    message = "Too many requests. Please wait a moment and try again."


def _body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details}}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(_body(exc.code, exc.message, exc.details), status_code=exc.status_code, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        # Only expose location + message; never echo back submitted values (may contain passwords).
        errors = [{"field": ".".join(str(p) for p in e.get("loc", ()) if p != "body"), "message": e.get("msg", "")}
                  for e in exc.errors()]
        return JSONResponse(_body("VALIDATION_ERROR", "Some fields are missing or invalid.", {"fields": errors}),
                            status_code=422)

    @app.exception_handler(HTTPException)
    async def _http(_: Request, exc: HTTPException):
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 401: "NOT_AUTHENTICATED", 403: "FORBIDDEN"}.get(
            exc.status_code, "HTTP_ERROR")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(_body(code, message), status_code=exc.status_code, headers=getattr(exc, "headers", None))

    @app.exception_handler(OperationalError)
    async def _db(_: Request, exc: OperationalError):
        logger.error("Database error: %s", exc.__class__.__name__)
        return JSONResponse(_body("DATABASE_UNAVAILABLE", "The service is temporarily unavailable. Please try again."),
                            status_code=503)

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception):
        logger.exception("Unhandled error")
        return JSONResponse(_body("INTERNAL_ERROR", "An unexpected error occurred."), status_code=500)
