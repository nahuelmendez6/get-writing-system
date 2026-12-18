from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import logger


class AIServiceException(Exception):
    """Base exception for AI Service errors."""

    def __init__(
        self,
        error_code: str,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class LLMTimeoutError(AIServiceException):
    def __init__(
        self,
        message: str = "Request to the AI model timed out.",
    ) -> None:
        super().__init__(
            error_code="LLM_TIMEOUT",
            message=message,
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        )


class LLMProviderError(AIServiceException):
    def __init__(
        self,
        message: str = "LLM provider error.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            error_code="LLM_PROVIDER_ERROR",
            message=message,
            status_code=status.HTTP_502_BAD_GATEWAY,
            details=details,
        )


class ZDRViolationError(AIServiceException):
    """Raised when an external LLM request violates Zero Data Retention requirements."""

    def __init__(
        self,
        message: str = "Zero Data Retention (ZDR) policy violation: data storage is not permitted.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            error_code="ZDR_VIOLATION",
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            details=details,
        )


class MinorConsentRequiredError(AIServiceException):
    """Raised when processing data of a minor without verified legal guardian consent."""

    def __init__(
        self,
        message: str = "Legal guardian consent is required for students under 14 years old (GDPR / LOPDGDD).",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            error_code="MINOR_CONSENT_REQUIRED",
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            details=details,
        )


class PrivacyComplianceError(AIServiceException):
    """Raised when a privacy, sanitization, or erasure operation fails validation."""

    def __init__(
        self,
        message: str = "Privacy or GDPR compliance error.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            error_code="PRIVACY_COMPLIANCE_ERROR",
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class InternalAuthError(AIServiceException):
    """Raised when inter-service authentication fails on internal endpoints."""

    def __init__(
        self,
        message: str = "Internal inter-service authentication is required or invalid.",
        status_code: int = status.HTTP_401_UNAUTHORIZED,
        error_code: str = "INTERNAL_AUTH_REQUIRED",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            error_code=error_code,
            message=message,
            status_code=status_code,
            details=details,
        )


class HomeworkGenerationError(AIServiceException):
    """Raised when homework_generator_graph cannot produce a valid, safe pack."""

    def __init__(
        self,
        message: str = "Could not generate a valid and safe homework pack after the permitted retries.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            error_code="HOMEWORK_GENERATION_FAILED",
            message=message,
            status_code=status.HTTP_502_BAD_GATEWAY,
            details=details,
        )


class DocumentExtractionError(AIServiceException):
    """Raised when an uploaded curriculum document fails size, extension, or parse checks."""

    def __init__(
        self,
        message: str = "Could not extract text from one or more documents.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            error_code="DOCUMENT_EXTRACTION_ERROR",
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class CurriculumIngestionError(AIServiceException):
    """Raised when curriculum_ingestor_graph cannot produce a valid CurriculumSeedSchema."""

    def __init__(
        self,
        message: str = "Could not generate a valid curriculum after the permitted retries.",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            error_code="CURRICULUM_INGESTION_FAILED",
            message=message,
            status_code=status.HTTP_502_BAD_GATEWAY,
            details=details,
        )


def setup_exception_handlers(app: FastAPI) -> None:
    """Setup standardized JSON error handlers."""

    @app.exception_handler(AIServiceException)
    async def ai_service_exception_handler(
        request: Request, exc: AIServiceException
    ) -> JSONResponse:
        logger.warning(
            "AI Service exception: %s (code=%s)",
            exc.message,
            exc.error_code,
            extra={"path": request.url.path, "details": exc.details},
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "detail": {
                    "error_code": exc.error_code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        error_code = (
            "NOT_FOUND" if exc.status_code == 404 else f"HTTP_{exc.status_code}"
        )
        msg = (
            exc.detail if isinstance(exc.detail, str) else "HTTP request error"
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "detail": {
                    "error_code": error_code,
                    "message": msg,
                    "details": {},
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning(
            "Validation error at %s: %s",
            request.url.path,
            str(exc.errors()),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "detail": {
                    "error_code": "VALIDATION_ERROR",
                    "message": "Validation error in the submitted payload.",
                    "details": {"errors": exc.errors()},
                }
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.error(
            "Unhandled exception in ai_service at %s: %s",
            request.url.path,
            str(exc),
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": {
                    "error_code": "INTERNAL_SERVER_ERROR",
                    "message": "An internal error occurred in the AI service.",
                    "details": {},
                }
            },
        )
