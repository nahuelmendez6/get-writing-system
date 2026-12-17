"""Pydantic v2 contracts for Curriculum Ingestion Jobs & Admin API (HW-BE-07)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.homework.exercise_schemas import HomeworkTokenUsage
from app.homework.models import CurriculumIngestionMode, CurriculumIngestionStatus
from app.homework.seeds.loader import ActionType, SeedLoadReport
from app.homework.seeds.schema import (
    CurriculumProfileSeedSchema,
    CurriculumSeedSchema,
)

CurriculumDocumentRole = Literal[
    "booklet",
    "bridging",
    "phonics",
    "teacher_guide",
    "syllabus",
    "other",
]


class CurriculumDocumentInput(BaseModel):
    """Base64-encoded curriculum source file forwarded to ai_service."""

    model_config = ConfigDict(extra="forbid")

    filename: str = Field(..., min_length=1, max_length=255)
    content_base64: str = Field(..., min_length=1)
    doc_role: CurriculumDocumentRole = Field(default="other")


class CurriculumIngestAIRequest(BaseModel):
    """Internal HTTP payload sent from backend to ai_service."""

    model_config = ConfigDict(extra="forbid")

    profile: CurriculumProfileSeedSchema
    documents: list[CurriculumDocumentInput] = Field(..., min_length=1, max_length=10)
    existing_curriculum_json: dict[str, Any] | None = None
    additional_instructions: str | None = Field(default=None, max_length=4000)
    use_mock: bool = False


class ExtractedFileSummarySchema(BaseModel):
    """Per-file extraction diagnostics returned by ai_service."""

    filename: str
    doc_role: CurriculumDocumentRole
    size_bytes: int = Field(..., ge=0)
    page_count: int = Field(..., ge=0)
    char_count: int = Field(..., ge=0)
    suspected_scanned_pages: list[int] = Field(default_factory=list)
    pii_redacted_count: int = Field(default=0, ge=0)
    pii_types: list[str] = Field(default_factory=list)


class ExtractionSummarySchema(BaseModel):
    """Aggregate extraction summary returned by ai_service."""

    total_files: int = Field(..., ge=0)
    total_pages: int = Field(..., ge=0)
    total_chars: int = Field(..., ge=0)
    suspected_scanned_pages: dict[str, list[int]] = Field(default_factory=dict)
    total_pii_redacted: int = Field(default=0, ge=0)
    pii_types: list[str] = Field(default_factory=list)
    files: list[ExtractedFileSummarySchema] = Field(default_factory=list)


class CurriculumIngestAIResponse(BaseModel):
    """Validated response from ai_service /internal/homework/curriculum/ingest."""

    seed_json: CurriculumSeedSchema
    extraction_summary: ExtractionSummarySchema
    warnings: list[str] = Field(default_factory=list)
    model_used: str
    prompt_version: str
    token_usage: HomeworkTokenUsage


class CurriculumIngestionDiffSchema(BaseModel):
    """Simulated dry-run diff comparing a draft CurriculumSeedSchema against DB."""

    profile_code: str
    profile_action: ActionType
    units_to_create: int = 0
    units_to_update: int = 0
    units_unchanged: int = 0
    items_to_create: int = 0
    items_to_update: int = 0
    items_unchanged: int = 0
    existing_unit_codes: list[str] = Field(default_factory=list)
    existing_item_codes: list[str] = Field(default_factory=list)
    missing_existing_unit_codes: list[str] = Field(default_factory=list)
    missing_existing_item_codes: list[str] = Field(default_factory=list)


class SourceFileMetaSchema(BaseModel):
    """Non-binary metadata of an uploaded source document stored in DB."""

    filename: str
    size_bytes: int = Field(..., ge=0)
    doc_role: CurriculumDocumentRole = "other"


class CurriculumIngestionJobSummarySchema(BaseModel):
    """Summary item for listing recent curriculum ingestion jobs."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_by: uuid.UUID | None = None
    created_by_name: str | None = None
    target_profile_code: str
    target_course_id: uuid.UUID | None = None
    mode: CurriculumIngestionMode
    status: CurriculumIngestionStatus
    source_files_meta: list[dict[str, Any]] = Field(default_factory=list)
    warnings_count: int = 0
    validation_errors_count: int = 0
    model_used: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def job_id(self) -> uuid.UUID:
        return self.id


class CurriculumIngestionJobDetailSchema(BaseModel):
    """Full detail response for a CurriculumIngestionJob including draft & DB diff."""

    id: uuid.UUID
    created_by: uuid.UUID | None = None
    created_by_name: str | None = None
    target_profile_code: str
    target_course_id: uuid.UUID | None = None
    mode: CurriculumIngestionMode
    status: CurriculumIngestionStatus
    source_files_meta: list[dict[str, Any]] = Field(default_factory=list)
    draft_json: dict[str, Any] | None = None
    extraction_summary: dict[str, Any] | None = None
    warnings_json: list[str] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)
    load_report_json: dict[str, Any] | None = None
    model_used: str | None = None
    token_usage_json: dict[str, Any] | None = None
    error_message: str | None = None
    diff_preview: CurriculumIngestionDiffSchema | None = None
    existing_unit_codes: list[str] = Field(default_factory=list)
    existing_item_codes: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def job_id(self) -> uuid.UUID:
        return self.id


class CurriculumIngestionDraftUpdateRequest(BaseModel):
    """PATCH request body saving coordinator edits to an ingestion draft."""

    draft_json: dict[str, Any] = Field(
        ...,
        description="Updated CurriculumSeedSchema JSON object",
    )


class CurriculumIngestionPublishResponse(BaseModel):
    """Response returned after publishing an ingestion job into PostgreSQL/SQLite."""

    job_id: uuid.UUID
    status: CurriculumIngestionStatus
    published_at: datetime
    load_report: SeedLoadReport
    profile_id: uuid.UUID | None = None
    assigned_course_id: uuid.UUID | None = None


class CurriculumJsonImportRequest(BaseModel):
    """Direct JSON seed import payload for technical fast-path loads."""

    seed_json: dict[str, Any]
    dry_run: bool = Field(
        default=True,
        description="When True, validates and returns diff without writing to DB.",
    )
    course_id: uuid.UUID | None = Field(
        default=None,
        description=(
            "Optional Course UUID to automatically link to the imported "
            "CurriculumProfile when dry_run=False."
        ),
    )


class CurriculumJsonImportResponse(BaseModel):
    """Result of direct JSON curriculum validation or load."""

    valid: bool
    dry_run: bool
    diff_preview: CurriculumIngestionDiffSchema | None = None
    load_report: SeedLoadReport | None = None
    validation_errors: list[str] = Field(default_factory=list)
    profile_id: uuid.UUID | None = None
    assigned_course_id: uuid.UUID | None = None


class CurriculumProfileEditorResponse(BaseModel):
    """Published curriculum payload prepared for manual editing in web UI."""

    profile_id: uuid.UUID
    seed_json: CurriculumSeedSchema
    existing_unit_codes: list[str] = Field(default_factory=list)
    existing_item_codes: list[str] = Field(default_factory=list)
    protected_unit_codes: list[str] = Field(
        default_factory=list,
        description=(
            "Units containing items referenced in weekly logs/attempts/mastery "
            "(editable, but cannot be deleted)."
        ),
    )
    protected_item_codes: list[str] = Field(
        default_factory=list,
        description=(
            "Items referenced in weekly logs/attempts/mastery "
            "(editable, but cannot be deleted)."
        ),
    )
    updated_at: datetime


class CurriculumProfileManualUpdateRequest(BaseModel):
    """PUT payload to manually modify an already-published CurriculumProfile."""

    seed_json: dict[str, Any] = Field(
        ...,
        description="Updated CurriculumSeedSchema JSON object for this profile.",
    )
    delete_removed: bool = Field(
        default=True,
        description=(
            "When True, deletes units/items omitted from seed_json if they are "
            "not referenced in student/teacher history."
        ),
    )


class CurriculumProfileManualUpdateResponse(BaseModel):
    """Result of manually updating a published curriculum profile."""

    profile_id: uuid.UUID
    load_report: SeedLoadReport
    deleted_unit_codes: list[str] = Field(default_factory=list)
    deleted_item_codes: list[str] = Field(default_factory=list)
    protected_unit_codes: list[str] = Field(default_factory=list)
    protected_item_codes: list[str] = Field(default_factory=list)
    seed_json: CurriculumSeedSchema
    updated_at: datetime


class CourseCurriculumProfileUpdateRequest(BaseModel):
    """Payload allowing ADMIN or assigned TEACHER to link/unlink a course profile."""

    curriculum_profile_id: uuid.UUID | None = Field(
        default=None,
        description="CurriculumProfile UUID to link to this course, or null to unlink.",
    )
