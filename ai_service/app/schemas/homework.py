"""Strict Pydantic v2 closed-archetype exercise and homework pack contracts.

Enforces zero free chat with minors by restricting generated exercises to the
7 closed interactive archetypes in ``ExerciseUnion`` with ``extra='forbid'`` and
strict cross-field ``@model_validator`` guards.
"""

import re
from collections import Counter
from enum import StrEnum
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    field_validator,
    model_validator,
)

GAP_MARKER_PATTERN = re.compile(r"\[(\d+)\]")
EDGE_PUNCTUATION = ".,!?;:\"'()[]{}¡¿"


class HomeworkArchetype(StrEnum):
    """Closed set of 7 interactive exercise archetypes (zero free chat)."""

    MULTIPLE_CHOICE = "multiple_choice"
    DIALOGUE_RESPONSE = "dialogue_response"
    FILL_BLANK_BANK = "fill_blank_bank"
    WORD_UNSCRAMBLE = "word_unscramble"
    BUCKET_SORT = "bucket_sort"
    SHORT_TEXT_CLOZE = "short_text_cloze"
    PHONICS_SOUND_MATCH = "phonics_sound_match"


DifficultyBand = Literal["support", "core", "plus"]
HomeworkPackType = Literal[
    "daily", "friday_quiz", "reinforcement", "festivity", "summer_review"
]
BucketKey = Literal["A", "B"]


def _normalize_text(value: str) -> str:
    return " ".join(value.strip().lower().split())


def _normalize_word_tokens(value: str) -> list[str]:
    tokens: list[str] = []
    for raw in value.strip().split():
        cleaned = raw.strip(EDGE_PUNCTUATION).lower()
        if cleaned:
            tokens.append(cleaned)
    return tokens


def _validate_non_empty_unique_strings(
    values: list[str],
    field_name: str,
) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in values:
        stripped = raw.strip()
        if not stripped:
            raise ValueError(f"{field_name} must not contain empty or blank entries.")
        norm = _normalize_text(stripped)
        if norm in seen:
            raise ValueError(
                f"{field_name} contains duplicate entry '{stripped}'."
            )
        seen.add(norm)
        cleaned.append(stripped)
    return cleaned


class BaseExercise(BaseModel):
    """Shared base fields for all 7 closed homework exercise archetypes."""

    model_config = ConfigDict(extra="forbid")

    exercise_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Unique identifier of the exercise within the pack",
    )
    curriculum_item_code: str = Field(
        ...,
        min_length=3,
        max_length=80,
        description="CurriculumItem.code targeted by this exercise",
    )
    difficulty_band: DifficultyBand = Field(
        ...,
        description="Pedagogical differentiation band (support | core | plus)",
    )
    prompt: str = Field(
        ...,
        min_length=3,
        max_length=1500,
        description="Clear, age-appropriate instruction or short reading stem",
    )
    hint: str = Field(
        ...,
        min_length=3,
        max_length=300,
        description="Helpful pedagogical hint revealed after the 1st failed attempt",
    )
    explanation: str | None = Field(
        default=None,
        max_length=500,
        description="System pedagogical explanation shown after exhausting attempts",
    )
    instruction_es: str | None = Field(
        default=None,
        max_length=300,
        description="Optional short Spanish instruction/guide for lower levels",
    )
    positive_feedback: str = Field(
        ...,
        min_length=2,
        max_length=300,
        description="Warm, encouraging reinforcement message",
    )
    audio_text: str | None = Field(
        default=None,
        max_length=500,
        description="Optional clean English text prepared for TTS playback",
    )

    @field_validator(
        "exercise_id",
        "curriculum_item_code",
        "prompt",
        "hint",
        "positive_feedback",
    )
    @classmethod
    def _strip_required_strings(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be blank.")
        return stripped


class MultipleChoiceExercise(BaseExercise):
    """Archetype 1: Multiple choice with 2-4 unique options."""

    archetype: Literal["multiple_choice"] = "multiple_choice"
    options: list[str] = Field(
        ...,
        min_length=2,
        max_length=4,
        description="2 to 4 unique answer options",
    )
    correct_option_index: int = Field(
        ...,
        ge=0,
        description="Zero-based index of the single correct option",
    )

    @field_validator("options")
    @classmethod
    def _validate_options(cls, value: list[str]) -> list[str]:
        return _validate_non_empty_unique_strings(value, "options")

    @model_validator(mode="after")
    def _validate_correct_index(self) -> Self:
        if self.correct_option_index >= len(self.options):
            raise ValueError(
                f"correct_option_index ({self.correct_option_index}) must be "
                f"less than len(options) ({len(self.options)})."
            )
        return self


class DialogueResponseExercise(BaseExercise):
    """Archetype 2: Cambridge A1 Movers Part 2 functional dialogue response."""

    archetype: Literal["dialogue_response"] = "dialogue_response"
    speaker_name: str = Field(
        ...,
        min_length=1,
        max_length=60,
        description="Character name speaking the line (e.g. Shopkeeper, Doctor)",
    )
    speaker_line: str = Field(
        ...,
        min_length=2,
        max_length=400,
        description="Utterance spoken by the character",
    )
    options: list[str] = Field(
        ...,
        min_length=2,
        max_length=4,
        description="2 to 4 functional dialogue options with grammatical distractors",
    )
    correct_option_index: int = Field(
        ...,
        ge=0,
        description="Zero-based index of the correct dialogue response",
    )

    @field_validator("speaker_name", "speaker_line")
    @classmethod
    def _strip_dialogue_fields(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Dialogue speaker fields must not be blank.")
        return stripped

    @field_validator("options")
    @classmethod
    def _validate_options(cls, value: list[str]) -> list[str]:
        return _validate_non_empty_unique_strings(value, "options")

    @model_validator(mode="after")
    def _validate_correct_index(self) -> Self:
        if self.correct_option_index >= len(self.options):
            raise ValueError(
                f"correct_option_index ({self.correct_option_index}) must be "
                f"less than len(options) ({len(self.options)})."
            )
        return self


class FillBlankBankExercise(BaseExercise):
    """Archetype 3: Sentence completion with touchable word bank or typing."""

    archetype: Literal["fill_blank_bank"] = "fill_blank_bank"
    sentence_template: str = Field(
        ...,
        min_length=5,
        max_length=400,
        description="Sentence containing '___' marking the blank to complete",
    )
    word_bank: list[str] = Field(
        default_factory=list,
        max_length=8,
        description="Candidate word chips (>= 2 required when allow_free_typing=False)",
    )
    accepted_answers: list[str] = Field(
        ...,
        min_length=1,
        max_length=10,
        description="Non-empty list of accepted normalized answers",
    )
    allow_free_typing: bool = Field(
        default=False,
        description="Allow short controlled typing (typically Plus band only)",
    )

    @field_validator("sentence_template")
    @classmethod
    def _validate_blank_marker(cls, value: str) -> str:
        stripped = value.strip()
        if "___" not in stripped:
            raise ValueError(
                "sentence_template must contain the blank placeholder '___'."
            )
        return stripped

    @field_validator("word_bank")
    @classmethod
    def _validate_word_bank(cls, value: list[str]) -> list[str]:
        return _validate_non_empty_unique_strings(value, "word_bank")

    @field_validator("accepted_answers")
    @classmethod
    def _validate_accepted_answers(cls, value: list[str]) -> list[str]:
        return _validate_non_empty_unique_strings(value, "accepted_answers")

    @model_validator(mode="after")
    def _validate_bank_consistency(self) -> Self:
        if not self.allow_free_typing:
            if len(self.word_bank) < 2:
                raise ValueError(
                    "word_bank must contain at least 2 options when "
                    "allow_free_typing is False."
                )
            normalized_bank = {_normalize_text(token) for token in self.word_bank}
            has_match = any(
                _normalize_text(answer) in normalized_bank
                for answer in self.accepted_answers
            )
            if not has_match:
                raise ValueError(
                    "At least one accepted_answer must appear in word_bank when "
                    "allow_free_typing is False."
                )
        return self


class WordUnscrambleExercise(BaseExercise):
    """Archetype 4: Tap-to-order word tokens forming a valid English sentence."""

    archetype: Literal["word_unscramble"] = "word_unscramble"
    scrambled_tokens: list[str] = Field(
        ...,
        min_length=2,
        max_length=16,
        description="Ordered/chunked tokens presented to the student to arrange",
    )
    accepted_sentences: list[str] = Field(
        ...,
        min_length=1,
        max_length=6,
        description="Valid target sentences constructible from scrambled_tokens",
    )

    @field_validator("scrambled_tokens")
    @classmethod
    def _validate_tokens(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for raw in value:
            stripped = raw.strip()
            if not stripped:
                raise ValueError("scrambled_tokens must not contain blank tokens.")
            cleaned.append(stripped)
        return cleaned

    @field_validator("accepted_sentences")
    @classmethod
    def _validate_sentences(cls, value: list[str]) -> list[str]:
        return _validate_non_empty_unique_strings(value, "accepted_sentences")

    @model_validator(mode="after")
    def _validate_token_alignment(self) -> Self:
        expected_words = Counter(_normalize_word_tokens(" ".join(self.scrambled_tokens)))
        for sentence in self.accepted_sentences:
            sentence_words = Counter(_normalize_word_tokens(sentence))
            if sentence_words != expected_words:
                raise ValueError(
                    f"accepted_sentence '{sentence}' does not match the words in "
                    "scrambled_tokens."
                )
        return self


class BucketSortItem(BaseModel):
    """Single card classified into Bucket A or Bucket B."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Word, phrase, or short sentence to classify",
    )
    correct_bucket: BucketKey = Field(
        ...,
        description="Target bucket key ('A' or 'B')",
    )

    @field_validator("text")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("BucketSortItem.text must not be blank.")
        return stripped


class BucketSortExercise(BaseExercise):
    """Archetype 5: Binary classification of 3-6 items into Bucket A or Bucket B."""

    archetype: Literal["bucket_sort"] = "bucket_sort"
    bucket_a_label: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Label for Bucket A",
    )
    bucket_b_label: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Label for Bucket B",
    )
    items: list[BucketSortItem] = Field(
        ...,
        min_length=3,
        max_length=6,
        description="3 to 6 unique items to sort into Bucket A or B",
    )

    @field_validator("bucket_a_label", "bucket_b_label")
    @classmethod
    def _strip_labels(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Bucket labels must not be blank.")
        return stripped

    @model_validator(mode="after")
    def _validate_buckets_and_items(self) -> Self:
        if _normalize_text(self.bucket_a_label) == _normalize_text(self.bucket_b_label):
            raise ValueError("bucket_a_label and bucket_b_label must be distinct.")

        seen_texts: set[str] = set()
        for item in self.items:
            norm = _normalize_text(item.text)
            if norm in seen_texts:
                raise ValueError(
                    f"BucketSortExercise contains duplicate item '{item.text}'."
                )
            seen_texts.add(norm)
        return self


class ClozeGap(BaseModel):
    """Individual numbered gap inside a ShortTextClozeExercise."""

    model_config = ConfigDict(extra="forbid")

    gap_number: int = Field(
        ...,
        ge=1,
        description="1-based gap number matching [gap_number] in text",
    )
    options: list[str] | None = Field(
        default=None,
        description=(
            "2-4 choices for Movers Part 4 cloze, or None for Movers Part 5 "
            "(1-3 word free input)"
        ),
    )
    accepted_answers: list[str] = Field(
        ...,
        min_length=1,
        max_length=8,
        description="Non-empty list of accepted answers for this gap",
    )
    max_words: int = Field(
        default=3,
        ge=1,
        le=3,
        description="Maximum words allowed for open Movers Part 5 gaps (1-3 words)",
    )

    @field_validator("accepted_answers")
    @classmethod
    def _validate_accepted_answers(cls, value: list[str]) -> list[str]:
        return _validate_non_empty_unique_strings(value, "accepted_answers")

    @field_validator("options")
    @classmethod
    def _validate_options(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        if len(value) < 2 or len(value) > 4:
            raise ValueError(
                "ClozeGap.options must contain between 2 and 4 options when provided."
            )
        return _validate_non_empty_unique_strings(value, "options")

    @model_validator(mode="after")
    def _validate_gap_answers(self) -> Self:
        if self.options is not None:
            normalized_options = {_normalize_text(opt) for opt in self.options}
            for answer in self.accepted_answers:
                if _normalize_text(answer) not in normalized_options:
                    raise ValueError(
                        f"Gap [{self.gap_number}] accepted answer '{answer}' "
                        "must match one of the provided options."
                    )
        else:
            for answer in self.accepted_answers:
                word_count = len(answer.split())
                if word_count < 1 or word_count > self.max_words:
                    raise ValueError(
                        f"Gap [{self.gap_number}] answer '{answer}' has {word_count} "
                        f"words, exceeding Movers Part 5 limit of {self.max_words}."
                    )
        return self


class ShortTextClozeExercise(BaseExercise):
    """Archetype 6: Short reading text with [1]..[n] gaps (Movers Part 4 & 5)."""

    archetype: Literal["short_text_cloze"] = "short_text_cloze"
    text: str = Field(
        ...,
        min_length=5,
        max_length=2500,
        description="Short reading passage containing numbered markers [1]..[n]",
    )
    gaps: list[ClozeGap] = Field(
        ...,
        min_length=1,
        max_length=10,
        description="Gap definitions corresponding 1:1 to [1]..[n] markers in text",
    )

    @field_validator("text")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("ShortTextClozeExercise.text must not be blank.")
        return stripped

    @model_validator(mode="after")
    def _validate_markers_match_gaps(self) -> Self:
        raw_markers = [int(match) for match in GAP_MARKER_PATTERN.findall(self.text)]
        if not raw_markers:
            raise ValueError(
                "ShortTextClozeExercise.text must contain at least one [i] gap marker."
            )
        if len(raw_markers) != len(set(raw_markers)):
            raise ValueError(
                "ShortTextClozeExercise.text contains duplicate [i] gap markers."
            )

        gap_numbers = [gap.gap_number for gap in self.gaps]
        if len(gap_numbers) != len(set(gap_numbers)):
            raise ValueError(
                "ShortTextClozeExercise.gaps contains duplicate gap_number entries."
            )

        expected_sequence = set(range(1, len(self.gaps) + 1))
        marker_set = set(raw_markers)
        gap_set = set(gap_numbers)

        if marker_set != gap_set:
            raise ValueError(
                f"Gap markers in text ({sorted(marker_set)}) do not match "
                f"gaps definitions ({sorted(gap_set)})."
            )
        if marker_set != expected_sequence:
            raise ValueError(
                f"Gap markers must be consecutive starting at [1]..[{len(self.gaps)}], "
                f"got {sorted(marker_set)}."
            )
        return self


class PhonicsSoundMatchExercise(BaseExercise):
    """Archetype 7: Jolly Phonics sound-to-word recognition (ready for GET 1-2)."""

    archetype: Literal["phonics_sound_match"] = "phonics_sound_match"
    target_phoneme: str = Field(
        ...,
        min_length=1,
        max_length=40,
        description="Target phoneme or grapheme (e.g. '/ʃ/' or 'sh')",
    )
    audio_asset_key: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Storage/TTS asset key for the cached phoneme audio",
    )
    options: list[str] = Field(
        ...,
        min_length=2,
        max_length=4,
        description="2 to 4 unique word/grapheme options",
    )
    correct_option_index: int = Field(
        ...,
        ge=0,
        description="Zero-based index of the matching option",
    )

    @field_validator("target_phoneme", "audio_asset_key")
    @classmethod
    def _strip_phonics_fields(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Phonics fields must not be blank.")
        return stripped

    @field_validator("options")
    @classmethod
    def _validate_options(cls, value: list[str]) -> list[str]:
        return _validate_non_empty_unique_strings(value, "options")

    @model_validator(mode="after")
    def _validate_correct_index(self) -> Self:
        if self.correct_option_index >= len(self.options):
            raise ValueError(
                f"correct_option_index ({self.correct_option_index}) must be "
                f"less than len(options) ({len(self.options)})."
            )
        return self


ExerciseUnion = Annotated[
    MultipleChoiceExercise
    | DialogueResponseExercise
    | FillBlankBankExercise
    | WordUnscrambleExercise
    | BucketSortExercise
    | ShortTextClozeExercise
    | PhonicsSoundMatchExercise,
    Field(discriminator="archetype"),
]

ExerciseUnionAdapter: TypeAdapter[ExerciseUnion] = TypeAdapter(ExerciseUnion)


class HomeworkProfileContext(BaseModel):
    """Anonymized level profile context forwarded from backend to ai_service."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=150)
    age_min: int = Field(..., ge=3, le=99)
    age_max: int = Field(..., ge=3, le=99)
    cefr_level: str = Field(..., min_length=2, max_length=20)
    hint_language: Literal["es", "en", "bilingual"] = Field(
        default="en",
        description="Language for hints, system explanations, and guides",
    )
    session_minutes_target: int = Field(default=10, gt=0, le=60)
    allowed_archetypes: list[HomeworkArchetype] = Field(..., min_length=1)
    band_defaults: dict[str, Any] = Field(default_factory=dict)
    tone_guidelines: str = Field(default="", max_length=2000)

    @field_validator("allowed_archetypes")
    @classmethod
    def _validate_unique_archetypes(
        cls, value: list[HomeworkArchetype]
    ) -> list[HomeworkArchetype]:
        if len(value) != len(set(value)):
            raise ValueError("allowed_archetypes must not contain duplicate entries.")
        return value

    @model_validator(mode="after")
    def _validate_age_bounds(self) -> Self:
        if self.age_max < self.age_min:
            raise ValueError(
                f"age_max ({self.age_max}) must be >= age_min ({self.age_min})."
            )
        return self


class CurriculumItemPromptContext(BaseModel):
    """Curricular item specification with traps, scaffolding, and examples."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., min_length=3, max_length=80)
    title: str = Field(..., min_length=2, max_length=250)
    item_type: Literal[
        "vocabulary",
        "grammar",
        "phonics",
        "bridging",
        "reading_writing",
        "listening",
    ]
    target_content: dict[str, Any] = Field(default_factory=dict)
    common_traps: list[Any] = Field(default_factory=list)
    scaffolding_rules: dict[str, Any] = Field(default_factory=dict)
    few_shot_examples: list[Any] = Field(default_factory=list)
    recycles_item_codes: list[str] = Field(default_factory=list)


class HomeworkGenerationRequest(BaseModel):
    """Zero-PII request contract from backend to ai_service for pack generation."""

    model_config = ConfigDict(extra="forbid")

    profile: HomeworkProfileContext
    pack_type: HomeworkPackType = Field(
        ...,
        description=(
            "Generation mode: daily, friday_quiz, reinforcement, festivity, or "
            "summer_review"
        ),
    )
    difficulty_band: DifficultyBand = Field(
        ...,
        description="Target pedagogical band (support | core | plus)",
    )
    weekly_items: list[CurriculumItemPromptContext] = Field(
        ...,
        min_length=1,
        description="Weekly class items selected by the teacher",
    )
    srs_review_items: list[CurriculumItemPromptContext] = Field(
        default_factory=list,
        description="Spaced-repetition / recycled review items (~30% of daily pack)",
    )
    teacher_notes: str | None = Field(
        default=None,
        max_length=2000,
        description="Optional anonymized teacher focus notes for the week",
    )
    previous_prompts_to_avoid: list[str] = Field(
        default_factory=list,
        description="Recent prompts to avoid repeating across consecutive days",
    )
    exercise_count: int = Field(
        ...,
        ge=1,
        le=15,
        description="Exact number of exercises requested in the pack",
    )

    @model_validator(mode="after")
    def _validate_unique_item_codes(self) -> Self:
        weekly_codes = [item.code for item in self.weekly_items]
        if len(weekly_codes) != len(set(weekly_codes)):
            raise ValueError("weekly_items must not contain duplicate item codes.")

        srs_codes = [item.code for item in self.srs_review_items]
        if len(srs_codes) != len(set(srs_codes)):
            raise ValueError("srs_review_items must not contain duplicate item codes.")
        return self


class HomeworkTokenUsage(BaseModel):
    """Token consumption and monetary cost metrics for BE-14 observability."""

    model_config = ConfigDict(extra="forbid")

    input_tokens: int = Field(..., ge=0)
    output_tokens: int = Field(..., ge=0)
    total_tokens: int = Field(..., ge=0)
    estimated_cost_eur: float = Field(..., ge=0.0)
    estimated_cost_usd: float = Field(default=0.0, ge=0.0)

    @model_validator(mode="after")
    def _validate_total_tokens(self) -> Self:
        minimum_total = self.input_tokens + self.output_tokens
        if self.total_tokens < minimum_total:
            raise ValueError(
                f"total_tokens ({self.total_tokens}) cannot be less than "
                f"input_tokens + output_tokens ({minimum_total})."
            )
        return self


class HomeworkPackOutput(BaseModel):
    """Structured output contract returned by ai_service for a generated pack."""

    model_config = ConfigDict(extra="forbid")

    pack_title: str = Field(..., min_length=2, max_length=200)
    estimated_minutes: int = Field(..., ge=1, le=30)
    exercises: list[ExerciseUnion] = Field(
        ...,
        min_length=1,
        max_length=15,
        description="Ordered closed-archetype exercises validated by ExerciseUnion",
    )
    model_used: str = Field(..., min_length=1, max_length=100)
    prompt_version: str = Field(..., min_length=1, max_length=50)
    token_usage: HomeworkTokenUsage

    @field_validator("pack_title", "model_used", "prompt_version")
    @classmethod
    def _strip_metadata(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Pack metadata fields must not be blank.")
        return stripped

    @model_validator(mode="after")
    def _validate_unique_exercise_ids(self) -> Self:
        seen: set[str] = set()
        for exercise in self.exercises:
            if exercise.exercise_id in seen:
                raise ValueError(
                    f"Duplicate exercise_id '{exercise.exercise_id}' in pack."
                )
            seen.add(exercise.exercise_id)
        return self


class FamilySummaryRequest(BaseModel):
    """Anonymized weekly activity payload for generating a British English family summary."""

    model_config = ConfigDict(extra="forbid")

    student_first_name: str = Field(
        ...,
        min_length=1,
        max_length=40,
        description="Student first name only (no surname, email, or ID)",
    )
    level_name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Human-readable level name (e.g. GET 3)",
    )
    week_label: str = Field(
        ...,
        min_length=3,
        max_length=100,
        description="Human-readable week label (e.g. 'Week of 5–9 October')",
    )
    days_practiced: int = Field(..., ge=0, le=7)
    total_minutes: int = Field(..., ge=0, le=600)
    current_streak: int = Field(..., ge=0, le=365)
    topics_covered: list[str] = Field(
        ...,
        min_length=1,
        max_length=20,
        description="Weekly topics taught in class",
    )
    friday_quiz_score: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Friday Mini-Quiz percentage score (0-100), or None if not taken",
    )
    mastered_topics: list[str] = Field(
        default_factory=list,
        max_length=20,
        description="Topics mastered (>= 80% accuracy)",
    )
    review_topics: list[str] = Field(
        default_factory=list,
        max_length=20,
        description="Topics to reinforce automatically next week (< 80% accuracy)",
    )
    common_traps_hit: list[str] = Field(
        default_factory=list,
        max_length=15,
        description="Typical Spanish-speaker mistakes observed during the week",
    )
    language: Literal["en", "es"] = "en"

    @field_validator("student_first_name")
    @classmethod
    def _validate_first_name_only(cls, value: str) -> str:
        stripped = " ".join(value.strip().split())
        if not stripped:
            raise ValueError("student_first_name must not be blank.")
        if "@" in stripped:
            raise ValueError("student_first_name must not contain an email address.")
        if len(stripped.split()) > 2:
            raise ValueError(
                "student_first_name must contain only the student's first name "
                "(no surnames)."
            )
        return stripped

    @field_validator("level_name", "week_label")
    @classmethod
    def _strip_required_labels(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be blank.")
        return stripped

    @field_validator(
        "topics_covered",
        "mastered_topics",
        "review_topics",
        "common_traps_hit",
    )
    @classmethod
    def _clean_topic_lists(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for raw in values:
            stripped = raw.strip()
            if not stripped:
                continue
            norm = _normalize_text(stripped)
            if norm not in seen:
                seen.add(norm)
                cleaned.append(stripped)
        return cleaned

    @model_validator(mode="after")
    def _validate_non_empty_topics(self) -> Self:
        if not self.topics_covered:
            raise ValueError("topics_covered must contain at least one topic.")
        return self


class FamilySummaryOutput(BaseModel):
    """4-block warm British English weekly family summary (mobile reading < 40 seconds)."""

    model_config = ConfigDict(extra="forbid")

    what_we_worked_on: str = Field(
        ...,
        min_length=15,
        max_length=420,
        description="Clear jargon-free summary of the week's topics in British English",
    )
    effort_and_consistency: str = Field(
        ...,
        min_length=15,
        max_length=420,
        description="Empathetic recognition of habit or guilt-free invitation",
    )
    strengths_and_next_steps: str = Field(
        ...,
        min_length=15,
        max_length=420,
        description="What the student masters and what we will reinforce next week",
    )
    home_tip_2min: str = Field(
        ...,
        min_length=15,
        max_length=420,
        description="Concrete 2-minute micro-activity for parents at home",
    )
    model_used: str = Field(..., min_length=1, max_length=100)
    prompt_version: str = Field(..., min_length=1, max_length=50)
    token_usage: HomeworkTokenUsage

    @field_validator(
        "what_we_worked_on",
        "effort_and_consistency",
        "strengths_and_next_steps",
        "home_tip_2min",
        "model_used",
        "prompt_version",
    )
    @classmethod
    def _strip_blocks(cls, value: str) -> str:
        stripped = " ".join(value.strip().split())
        if not stripped:
            raise ValueError("Summary blocks and metadata must not be blank.")
        return stripped
