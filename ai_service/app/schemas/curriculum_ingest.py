"""Strict Pydantic v2 contracts for AI-assisted Curriculum Ingestion (HW-AI-04).

Produces a ``seed_json`` strictly 1:1 compatible with backend's
``CurriculumSeedSchema`` (``schema_version = "1.0"``).
"""

from __future__ import annotations

from typing import Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.graphs.curriculum_ingestor.seasonal_taxonomy import (
    CATALOG_BY_SLUG,
    SEASON_TAG_REGEX,
    derive_dynamic_festivity_slug,
    match_catalog_festivity,
    normalize_season_slug,
)
from app.schemas.homework import HomeworkArchetype, HomeworkTokenUsage

CODE_REGEX = r"^[A-Z0-9][A-Z0-9_-]+$"
VALID_LEARNING_BANDS: frozenset[str] = frozenset({"support", "core", "plus"})

CurriculumDocumentRole = Literal[
    "booklet",
    "bridging",
    "phonics",
    "teacher_guide",
    "syllabus",
    "other",
]
CurriculumUnitType = Literal[
    "book",
    "bridging",
    "phonics",
    "festivity",
    "summer_review",
]
CurriculumItemType = Literal[
    "vocabulary",
    "grammar",
    "phonics",
    "bridging",
    "reading_writing",
    "listening",
]


class CurriculumItemSeedSchema(BaseModel):
    """Mirrored seed schema for an atomic teachable curriculum item."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(
        ...,
        min_length=3,
        max_length=80,
        pattern=CODE_REGEX,
        description="Unique uppercase curriculum item code",
    )
    title: str = Field(
        ...,
        min_length=2,
        max_length=250,
        description="Teacher-facing title for the weekly checklist",
    )
    item_type: CurriculumItemType = Field(
        ...,
        description="Pedagogical category of this curriculum item",
    )
    target_content: dict[str, Any] = Field(
        default_factory=dict,
        description="Structured vocabulary, grammar, and communicative targets",
    )
    common_traps: list[Any] = Field(
        default_factory=list,
        description="Typical Spanish-speaker errors and Cambridge exam pitfalls",
    )
    scaffolding_rules: dict[str, Any] = Field(
        default_factory=dict,
        description="Differentiation instructions keyed by support, core, plus",
    )
    few_shot_examples: list[Any] = Field(
        default_factory=list,
        description="Reference exercise examples aligned with closed archetypes",
    )
    recycles_item_codes: list[str] = Field(
        default_factory=list,
        description="Prior curriculum item codes recycled for spaced repetition",
    )
    sort_order: int = Field(
        ...,
        ge=0,
        description="Display order within the parent unit",
    )

    @field_validator("scaffolding_rules")
    @classmethod
    def validate_scaffolding_band_keys(cls, value: dict[str, Any]) -> dict[str, Any]:
        invalid_keys = set(value.keys()) - VALID_LEARNING_BANDS
        if invalid_keys:
            invalid_list = ", ".join(sorted(invalid_keys))
            raise ValueError(
                f"scaffolding_rules contains invalid band key(s): {invalid_list}. "
                "Allowed keys: support, core, plus."
            )
        return value

    @field_validator("recycles_item_codes")
    @classmethod
    def validate_recycles_unique(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        duplicates: list[str] = []
        for code in value:
            if code in seen:
                duplicates.append(code)
            seen.add(code)
        if duplicates:
            dup_str = ", ".join(sorted(set(duplicates)))
            raise ValueError(f"Duplicate code(s) in recycles_item_codes: {dup_str}")
        return value

    @model_validator(mode="after")
    def validate_no_self_recycle(self) -> Self:
        if self.code in self.recycles_item_codes:
            raise ValueError(
                f"Curriculum item '{self.code}' cannot reference itself in "
                "recycles_item_codes."
            )
        return self


class CurriculumUnitSeedSchema(BaseModel):
    """Mirrored seed schema for a curriculum unit."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(
        ...,
        min_length=3,
        max_length=50,
        pattern=CODE_REGEX,
        description="Unique uppercase unit code (e.g., GET2-U1, GET2-BM1)",
    )
    title: str = Field(
        ...,
        min_length=2,
        max_length=200,
        description="Human-readable unit title",
    )
    unit_type: CurriculumUnitType = Field(
        ...,
        description="Unit category: book, bridging, phonics, festivity, or summer_review",
    )
    term: int = Field(
        ...,
        ge=1,
        le=4,
        description="Academic term (1, 2, 3, or 4 for Summer Review)",
    )
    season_tag: str | None = Field(
        default=None,
        min_length=2,
        max_length=40,
        pattern=SEASON_TAG_REGEX,
        description=(
            "Normalized lowercase seasonal/festivity slug "
            "(e.g. halloween, christmas, carnival, easter, summer, or dynamic festivity slug)"
        ),
    )
    sort_order: int = Field(
        ...,
        ge=0,
        description="Display order within the term",
    )
    paired_unit_code: str | None = Field(
        default=None,
        min_length=3,
        max_length=50,
        pattern=CODE_REGEX,
        description="Optional paired book/bridging unit code",
    )
    items: list[CurriculumItemSeedSchema] = Field(
        ...,
        min_length=1,
        description="Ordered curriculum items belonging to this unit",
    )

    @field_validator("season_tag", mode="before")
    @classmethod
    def normalize_season_tag_field(cls, value: Any) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return None
            normalized = normalize_season_slug(stripped)
            if normalized is None:
                raise ValueError(
                    f"Invalid season_tag '{value}'. Must be a lowercase slug (e.g. halloween, christmas, easter, summer)."
                )
            return normalized
        return value

    @model_validator(mode="after")
    def validate_no_self_pairing_and_seasonal_consistency(self) -> Self:
        if self.paired_unit_code is not None and self.paired_unit_code == self.code:
            raise ValueError(
                f"Curriculum unit '{self.code}' cannot set paired_unit_code to itself."
            )
        if self.unit_type == "summer_review" or self.season_tag == "summer":
            self.unit_type = "summer_review"
            self.term = 4
            self.season_tag = "summer"
        elif self.unit_type == "festivity":
            matched = match_catalog_festivity(
                f"{self.title} {self.code.replace('_', ' ').replace('-', ' ')}"
            )
            if matched is not None and matched.is_summer:
                self.unit_type = "summer_review"
                self.term = 4
                self.season_tag = "summer"
            else:
                if not self.season_tag:
                    self.season_tag = (
                        matched.slug
                        if matched is not None
                        else derive_dynamic_festivity_slug(self.title, self.code)
                    )
                elif matched is not None and self.season_tag != matched.slug:
                    self.season_tag = matched.slug
                spec = CATALOG_BY_SLUG.get(self.season_tag)
                if spec is not None and not spec.is_summer:
                    self.term = spec.default_term
                elif self.term == 4:
                    self.term = 1
        else:
            self.season_tag = None
            if self.term == 4:
                self.term = 3
        return self


class CurriculumProfileSeedSchema(BaseModel):
    """Mirrored seed schema for a multi-level curriculum profile."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(
        ...,
        min_length=3,
        max_length=50,
        pattern=CODE_REGEX,
        description="Unique uppercase profile code (e.g., GET_3)",
    )
    name: str = Field(
        ...,
        min_length=2,
        max_length=150,
        description="Display name of the curriculum level",
    )
    age_min: int = Field(..., ge=3, description="Minimum learner age in years")
    age_max: int = Field(..., ge=3, description="Maximum learner age in years")
    cefr_level: str = Field(
        ...,
        min_length=2,
        max_length=20,
        description="CEFR / Cambridge level descriptor",
    )
    hint_language: Literal["es", "en", "bilingual"] = Field(
        default="en",
        description="Language for student hints, guides, and system explanations",
    )
    session_minutes_target: int = Field(
        default=10,
        gt=0,
        description="Target minutes per daily homework session",
    )
    exercises_per_daily_pack: int = Field(
        default=7,
        gt=0,
        description="Number of exercises per daily pack",
    )
    exercises_per_friday_quiz: int = Field(
        default=10,
        gt=0,
        description="Number of exercises in the Friday Mini-Quiz",
    )
    allowed_archetypes: list[HomeworkArchetype] = Field(
        ...,
        min_length=1,
        description="Closed subset of allowed interactive exercise archetypes",
    )
    band_defaults: dict[str, Any] = Field(
        default_factory=dict,
        description="Default scaffolding configuration per band (support/core/plus)",
    )
    tone_guidelines: str = Field(
        default="",
        description="Age-appropriate tone and British English prompt guidelines",
    )

    @field_validator("allowed_archetypes")
    @classmethod
    def validate_unique_archetypes(
        cls, value: list[HomeworkArchetype]
    ) -> list[HomeworkArchetype]:
        if len(value) != len(set(value)):
            raise ValueError("allowed_archetypes must not contain duplicate entries.")
        return value

    @field_validator("band_defaults")
    @classmethod
    def validate_band_default_keys(cls, value: dict[str, Any]) -> dict[str, Any]:
        invalid_keys = set(value.keys()) - VALID_LEARNING_BANDS
        if invalid_keys:
            invalid_list = ", ".join(sorted(invalid_keys))
            raise ValueError(
                f"band_defaults contains invalid band key(s): {invalid_list}. "
                "Allowed keys: support, core, plus."
            )
        return value

    @model_validator(mode="after")
    def validate_age_range(self) -> Self:
        if self.age_max < self.age_min:
            raise ValueError(
                f"age_max ({self.age_max}) must be greater than or equal to "
                f"age_min ({self.age_min})."
            )
        return self


class CurriculumSeedSchema(BaseModel):
    """Root JSON seed contract 1:1 compatible with backend loader.py."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(
        default="1.0",
        pattern=r"^\d+\.\d+$",
        description="Semantic major.minor version of the curriculum seed contract",
    )
    profile: CurriculumProfileSeedSchema
    units: list[CurriculumUnitSeedSchema] = Field(
        ...,
        min_length=1,
        description="Ordered units belonging to this curriculum profile",
    )

    @model_validator(mode="after")
    def validate_cross_references(self) -> Self:
        unit_codes: set[str] = set()
        for unit in self.units:
            if unit.code in unit_codes:
                raise ValueError(f"Duplicate unit code in seed file: '{unit.code}'")
            unit_codes.add(unit.code)

        for unit in self.units:
            if (
                unit.paired_unit_code is not None
                and unit.paired_unit_code not in unit_codes
            ):
                raise ValueError(
                    f"Unit '{unit.code}' references unknown paired_unit_code "
                    f"'{unit.paired_unit_code}'."
                )

        item_codes: set[str] = set()
        for unit in self.units:
            for item in unit.items:
                if item.code in item_codes:
                    raise ValueError(
                        f"Duplicate curriculum item code in seed file: '{item.code}'"
                    )
                item_codes.add(item.code)

        for unit in self.units:
            for item in unit.items:
                for recycled_code in item.recycles_item_codes:
                    if recycled_code not in item_codes:
                        raise ValueError(
                            f"Curriculum item '{item.code}' references unknown "
                            f"recycles_item_codes entry '{recycled_code}'."
                        )
        return self


class CurriculumDocumentInput(BaseModel):
    """Base64-encoded curriculum document sent to ai_service for extraction."""

    model_config = ConfigDict(extra="forbid")

    filename: str = Field(..., min_length=1, max_length=255)
    content_base64: str = Field(..., min_length=1)
    doc_role: CurriculumDocumentRole = Field(default="other")


class CurriculumIngestRequest(BaseModel):
    """Internal request contract for POST /internal/homework/curriculum/ingest."""

    model_config = ConfigDict(extra="forbid")

    profile: CurriculumProfileSeedSchema
    documents: list[CurriculumDocumentInput] = Field(
        ...,
        min_length=1,
        max_length=10,
        description="1 to 10 base64-encoded PDF/DOCX/TXT/MD documents",
    )
    existing_curriculum_json: dict[str, Any] | None = Field(
        default=None,
        description=(
            "Optional existing CurriculumSeedSchema JSON for update mode "
            "(preserves existing unit/item codes)"
        ),
    )
    additional_instructions: str | None = Field(
        default=None,
        max_length=4000,
        description="Optional coordinator instructions to guide structuring",
    )
    use_mock: bool = Field(
        default=False,
        description=(
            "Force deterministic offline mock generation (zero LLM tokens; "
            "used by CLI --mock and CI tests)"
        ),
    )


class ExtractedFileSummary(BaseModel):
    """Per-file extraction metrics and scanned-page diagnostics."""

    model_config = ConfigDict(extra="forbid")

    filename: str
    doc_role: CurriculumDocumentRole
    size_bytes: int = Field(..., ge=0)
    page_count: int = Field(..., ge=0)
    char_count: int = Field(..., ge=0)
    suspected_scanned_pages: list[int] = Field(default_factory=list)
    pii_redacted_count: int = Field(default=0, ge=0)
    pii_types: list[str] = Field(default_factory=list)


class ExtractionSummary(BaseModel):
    """Aggregate extraction report across all uploaded curriculum documents."""

    model_config = ConfigDict(extra="forbid")

    total_files: int = Field(..., ge=0)
    total_pages: int = Field(..., ge=0)
    total_chars: int = Field(..., ge=0)
    suspected_scanned_pages: dict[str, list[int]] = Field(default_factory=dict)
    total_pii_redacted: int = Field(default=0, ge=0)
    pii_types: list[str] = Field(default_factory=list)
    files: list[ExtractedFileSummary] = Field(default_factory=list)


class CurriculumIngestResponse(BaseModel):
    """Validated response contract for POST /internal/homework/curriculum/ingest."""

    model_config = ConfigDict(extra="forbid")

    seed_json: CurriculumSeedSchema
    extraction_summary: ExtractionSummary
    warnings: list[str] = Field(default_factory=list)
    model_used: str = Field(..., min_length=1, max_length=100)
    prompt_version: str = Field(..., min_length=1, max_length=50)
    token_usage: HomeworkTokenUsage
