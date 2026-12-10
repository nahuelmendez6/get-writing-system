"""Internal HTTP client communicating with decoupled ai_service (HW-BE-03).

Strictly respects Principle 1.2: ``backend`` never imports LangGraph or any code
from ``ai_service``. All exchanges happen over internal HTTP using strict
Pydantic v2 contracts (``HomeworkGenerationRequest`` -> ``HomeworkPackOutput``).
"""

from typing import Protocol

import httpx
from pydantic import ValidationError

from app.core.config import settings
from app.core.logging import logger
from app.homework.exercise_schemas import (
    FamilySummaryOutput,
    FamilySummaryRequest,
    HomeworkGenerationRequest,
    HomeworkPackOutput,
)
from app.homework.ingestion_schemas import (
    CurriculumIngestAIRequest,
    CurriculumIngestAIResponse,
)


class HomeworkAIServiceError(Exception):
    """Raised when ai_service cannot return a valid HomeworkPackOutput."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = True,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retryable = retryable


class HomeworkAIClientProtocol(Protocol):
    """Minimal async interface for injecting fake/mock AI clients in tests."""

    async def generate_pack(
        self, request: HomeworkGenerationRequest
    ) -> HomeworkPackOutput:
        """Request a validated HomeworkPackOutput from ai_service."""
        ...


class FamilySummaryAIClientProtocol(Protocol):
    """Minimal async interface for family summary generation via ai_service."""

    async def generate_family_summary(
        self, request: FamilySummaryRequest
    ) -> FamilySummaryOutput:
        """Request a validated Spanish FamilySummaryOutput from ai_service."""
        ...


class CurriculumIngestAIClientProtocol(Protocol):
    """Minimal async interface for curriculum document ingestion via ai_service."""

    async def ingest_curriculum(
        self,
        request: CurriculumIngestAIRequest,
        *,
        timeout_seconds: float = 120.0,
    ) -> CurriculumIngestAIResponse:
        """Request extraction + structuring of curriculum documents from ai_service."""
        ...


class HomeworkAIServiceClient:
    """Async HTTP client calling internal ai_service homework endpoints."""

    GENERATE_PATH = "/internal/homework/generate"
    FAMILY_SUMMARY_PATH = "/internal/homework/family-summary"
    CURRICULUM_INGEST_PATH = "/internal/homework/curriculum/ingest"

    def __init__(
        self,
        *,
        base_url: str | None = None,
        internal_api_key: str | None = None,
        timeout_seconds: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        raw_base = base_url if base_url is not None else settings.AI_SERVICE_URL
        self.base_url = raw_base.rstrip("/")
        self.internal_api_key = (
            internal_api_key
            if internal_api_key is not None
            else settings.AI_SERVICE_INTERNAL_API_KEY
        ).strip()
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.AI_SERVICE_TIMEOUT_SECONDS
        )
        self._transport = transport

    def _build_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if self.internal_api_key:
            headers["X-Internal-API-Key"] = self.internal_api_key
        return headers

    async def generate_pack(
        self, request: HomeworkGenerationRequest
    ) -> HomeworkPackOutput:
        """Send a zero-PII HomeworkGenerationRequest and validate HomeworkPackOutput."""
        timeout = httpx.Timeout(
            timeout=self.timeout_seconds,
            connect=min(5.0, self.timeout_seconds),
        )
        payload = request.model_dump(mode="json")

        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    self.GENERATE_PATH,
                    json=payload,
                    headers=self._build_headers(),
                )
        except httpx.TimeoutException as exc:
            logger.warning(
                "Timeout calling ai_service homework generator",
                extra={
                    "profile_code": request.profile.code,
                    "pack_type": request.pack_type,
                    "timeout_seconds": self.timeout_seconds,
                },
            )
            raise HomeworkAIServiceError(
                "Tiempo de espera agotado al contactar ai_service.",
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            logger.warning(
                "Network error calling ai_service homework generator",
                extra={
                    "profile_code": request.profile.code,
                    "pack_type": request.pack_type,
                    "error_type": type(exc).__name__,
                },
            )
            raise HomeworkAIServiceError(
                "No se pudo conectar con ai_service para generar deberes.",
                retryable=True,
            ) from exc

        if response.status_code >= 400:
            retryable = response.status_code >= 500 or response.status_code == 429
            logger.warning(
                "ai_service returned non-success status during homework generation",
                extra={
                    "status_code": response.status_code,
                    "profile_code": request.profile.code,
                    "pack_type": request.pack_type,
                },
            )
            raise HomeworkAIServiceError(
                f"ai_service devolvió HTTP {response.status_code}.",
                status_code=response.status_code,
                retryable=retryable,
            )

        try:
            raw_body = response.json()
            return HomeworkPackOutput.model_validate(raw_body)
        except (ValueError, ValidationError) as exc:
            logger.error(
                "Invalid HomeworkPackOutput received from ai_service",
                extra={
                    "profile_code": request.profile.code,
                    "pack_type": request.pack_type,
                    "error_type": type(exc).__name__,
                },
            )
            raise HomeworkAIServiceError(
                "La respuesta de ai_service no cumple el contrato HomeworkPackOutput.",
                status_code=response.status_code,
                retryable=False,
            ) from exc

    async def generate_family_summary(
        self, request: FamilySummaryRequest
    ) -> FamilySummaryOutput:
        """Send an anonymized FamilySummaryRequest and validate FamilySummaryOutput."""
        timeout = httpx.Timeout(
            timeout=self.timeout_seconds,
            connect=min(5.0, self.timeout_seconds),
        )
        payload = request.model_dump(mode="json")

        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    self.FAMILY_SUMMARY_PATH,
                    json=payload,
                    headers=self._build_headers(),
                )
        except httpx.TimeoutException as exc:
            logger.warning(
                "Timeout calling ai_service family summary generator",
                extra={"level_name": request.level_name},
            )
            raise HomeworkAIServiceError(
                "Tiempo de espera agotado al generar el resumen familiar.",
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            logger.warning(
                "Network error calling ai_service family summary generator",
                extra={
                    "level_name": request.level_name,
                    "error_type": type(exc).__name__,
                },
            )
            raise HomeworkAIServiceError(
                "No se pudo conectar con ai_service para el resumen familiar.",
                retryable=True,
            ) from exc

        if response.status_code >= 400:
            retryable = response.status_code >= 500 or response.status_code == 429
            raise HomeworkAIServiceError(
                f"ai_service devolvió HTTP {response.status_code} en family-summary.",
                status_code=response.status_code,
                retryable=retryable,
            )

        try:
            raw_body = response.json()
            return FamilySummaryOutput.model_validate(raw_body)
        except (ValueError, ValidationError) as exc:
            raise HomeworkAIServiceError(
                "La respuesta de ai_service no cumple el contrato FamilySummaryOutput.",
                status_code=response.status_code,
                retryable=False,
            ) from exc

    async def ingest_curriculum(
        self,
        request: CurriculumIngestAIRequest,
        *,
        timeout_seconds: float = 120.0,
    ) -> CurriculumIngestAIResponse:
        """Send curriculum documents to ai_service and validate response."""
        effective_timeout = max(timeout_seconds, self.timeout_seconds)
        timeout = httpx.Timeout(
            timeout=effective_timeout,
            connect=min(10.0, effective_timeout),
        )
        payload = request.model_dump(mode="json")

        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    self.CURRICULUM_INGEST_PATH,
                    json=payload,
                    headers=self._build_headers(),
                )
        except httpx.TimeoutException as exc:
            logger.warning(
                "Timeout calling ai_service curriculum ingestor",
                extra={
                    "profile_code": request.profile.code,
                    "timeout_seconds": effective_timeout,
                },
            )
            raise HomeworkAIServiceError(
                "Tiempo de espera agotado al procesar los documentos curriculares.",
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            logger.warning(
                "Network error calling ai_service curriculum ingestor",
                extra={
                    "profile_code": request.profile.code,
                    "error_type": type(exc).__name__,
                },
            )
            raise HomeworkAIServiceError(
                "No se pudo conectar con ai_service para ingerir el currículo.",
                retryable=True,
            ) from exc

        if response.status_code >= 400:
            retryable = response.status_code >= 500 or response.status_code == 429
            detail_msg = ""
            try:
                err_json = response.json()
                detail_obj = err_json.get("detail", {})
                if isinstance(detail_obj, dict) and detail_obj.get("message"):
                    detail_msg = f" ({detail_obj['message']})"
            except Exception:
                pass
            raise HomeworkAIServiceError(
                f"ai_service devolvió HTTP {response.status_code} en "
                f"curriculum/ingest{detail_msg}.",
                status_code=response.status_code,
                retryable=retryable,
            )

        try:
            raw_body = response.json()
            return CurriculumIngestAIResponse.model_validate(raw_body)
        except (ValueError, ValidationError) as exc:
            raise HomeworkAIServiceError(
                "La respuesta de ai_service no cumple CurriculumIngestAIResponse.",
                status_code=response.status_code,
                retryable=False,
            ) from exc
