"""Pydantic v2 multi-level curriculum seed contract and cross-reference validators."""

from enum import StrEnum
from typing import Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from app.homework.models import CurriculumItemType, UnitType
from app.homework.seasonal_taxonomy import (
    CATALOG_BY_SLUG,
    SEASON_TAG_REGEX,
    derive_dynamic_festivity_slug,
    match_catalog_festivity,
    normalize_season_slug,
)

CODE_REGEX = r"^[A-Z0-9][A-Z0-9_-]+$"
VALID_LEARNING_BANDS: frozenset[str] = frozenset({"support", "core", "plus"})


class AllowedArchetype(StrEnum):
    """Closed set of 7 interactive exercise archetypes allowed by the Homework Agent."""

    MULTIPLE_CHOICE = "multiple_choice"
    DIALOGUE_RESPONSE = "dialogue_response"
    FILL_BLANK_BANK = "fill_blank_bank"
    WORD_UNSCRAMBLE = "word_unscramble"
    BUCKET_SORT = "bucket_sort"
    SHORT_TEXT_CLOZE = "short_text_cloze"
    PHONICS_SOUND_MATCH = "phonics_sound_match"


class CurriculumItemSeedSchema(BaseModel):
    """Seed schema for an atomic teachable curriculum item."""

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
        """Ensure scaffolding_rules only uses valid learning band keys."""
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
        """Reject duplicate item codes inside recycles_item_codes."""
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
        """Reject items that reference themselves in recycles_item_codes."""
        if self.code in self.recycles_item_codes:
            raise ValueError(
                f"Curriculum item '{self.code}' cannot reference itself in "
                "recycles_item_codes."
            )
        return self


class CurriculumUnitSeedSchema(BaseModel):
    """Seed schema for a curriculum unit (booklet, bridging module, or phonics)."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(
        ...,
        min_length=3,
        max_length=50,
        pattern=CODE_REGEX,
        description="Unique uppercase unit code (e.g., GET3-U1, GET3-BM1)",
    )
    title: str = Field(
        ...,
        min_length=2,
        max_length=200,
        description="Human-readable unit title",
    )
    unit_type: UnitType = Field(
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
        """Normalize empty strings to None and coerce festivity tags to clean slugs."""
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
        """Ensure a unit does not pair with itself and seasonal metadata is consistent."""
        if self.paired_unit_code is not None and self.paired_unit_code == self.code:
            raise ValueError(
                f"Curriculum unit '{self.code}' cannot set paired_unit_code to itself."
            )

        if self.unit_type == UnitType.SUMMER_REVIEW or self.season_tag == "summer":
            self.unit_type = UnitType.SUMMER_REVIEW
            self.term = 4
            self.season_tag = "summer"
        elif self.unit_type == UnitType.FESTIVITY:
            matched = match_catalog_festivity(
                f"{self.title} {self.code.replace('_', ' ').replace('-', ' ')}"
            )
            if matched is not None and matched.is_summer:
                self.unit_type = UnitType.SUMMER_REVIEW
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
                    # Guard against mismatched tags such as Halloween tagged as Christmas
                    self.season_tag = matched.slug
                spec = CATALOG_BY_SLUG.get(self.season_tag)
                if spec is not None and not spec.is_summer:
                    self.term = spec.default_term
                elif self.term == 4:
                    self.term = 1
        else:
            # Regular academic units (book, bridging, phonics) belong to Terms 1-3 only
            self.season_tag = None
            if self.term == 4:
                self.term = 3

        return self


class CurriculumProfileSeedSchema(BaseModel):
    """Seed schema for a multi-level curriculum profile (e.g., GET_1..GET_6, Teens)."""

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
        default="es",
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
    allowed_archetypes: list[AllowedArchetype] = Field(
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
        cls, value: list[AllowedArchetype]
    ) -> list[AllowedArchetype]:
        """Reject duplicate archetypes in allowed_archetypes."""
        if len(value) != len(set(value)):
            raise ValueError("allowed_archetypes must not contain duplicate entries.")
        return value

    @field_validator("band_defaults")
    @classmethod
    def validate_band_default_keys(cls, value: dict[str, Any]) -> dict[str, Any]:
        """Ensure band_defaults only uses valid learning band keys."""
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
        """Ensure age_max is greater than or equal to age_min."""
        if self.age_max < self.age_min:
            raise ValueError(
                f"age_max ({self.age_max}) must be greater than or equal to "
                f"age_min ({self.age_min})."
            )
        return self


class CurriculumSeedSchema(BaseModel):
    """Root JSON seed contract for loading a complete level curriculum."""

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
    def validate_cross_references(self, info: ValidationInfo) -> Self:
        """Verify code uniqueness and internal referential integrity."""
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

        allow_external = bool(
            isinstance(info.context, dict)
            and info.context.get("allow_external_recycle_codes", False)
        )
        if not allow_external:
            for unit in self.units:
                for item in unit.items:
                    for recycled_code in item.recycles_item_codes:
                        if recycled_code not in item_codes:
                            raise ValueError(
                                f"Curriculum item '{item.code}' references unknown "
                                f"recycles_item_codes entry '{recycled_code}'."
                            )

        return self
