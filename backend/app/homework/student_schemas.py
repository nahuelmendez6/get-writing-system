"""Student-safe Pydantic v2 serializers stripping solutions & private bands (HW-BE-03).

Security invariants enforced structurally via ``ConfigDict(extra="forbid")``:
- NEVER exposes ``correct_option_index``
- NEVER exposes ``accepted_answers`` or ``accepted_sentences``
- NEVER exposes ``correct_bucket``
- NEVER exposes ``learning_band``, ``band_snapshot``, or ``difficulty_band``
- NEVER exposes ``hint`` or ``positive_feedback`` prior to student attempt grading
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.homework.exercise_schemas import (
    BucketKey,
    BucketSortExercise,
    DialogueResponseExercise,
    ExerciseUnion,
    ExerciseUnionAdapter,
    FillBlankBankExercise,
    MultipleChoiceExercise,
    PhonicsSoundMatchExercise,
    ShortTextClozeExercise,
    WordUnscrambleExercise,
)
from app.homework.models import HomeworkPack, HomeworkPackKind, HomeworkPackStatus


class StudentBaseExercisePublicSchema(BaseModel):
    """Sanitized base exercise fields sent to the student browser."""

    model_config = ConfigDict(extra="forbid")

    exercise_id: str = Field(..., min_length=1, max_length=64)
    curriculum_item_code: str = Field(..., min_length=3, max_length=80)
    prompt: str = Field(..., min_length=3, max_length=1500)
    instruction_es: str | None = Field(default=None, max_length=300)
    audio_text: str | None = Field(default=None, max_length=500)


class StudentMultipleChoicePublicSchema(StudentBaseExercisePublicSchema):
    """Archetype 1 (student-safe): options without correct_option_index."""

    archetype: Literal["multiple_choice"] = "multiple_choice"
    options: list[str] = Field(..., min_length=2, max_length=4)


class StudentDialogueResponsePublicSchema(StudentBaseExercisePublicSchema):
    """Archetype 2 (student-safe): speaker line and options without correct index."""

    archetype: Literal["dialogue_response"] = "dialogue_response"
    speaker_name: str = Field(..., min_length=1, max_length=60)
    speaker_line: str = Field(..., min_length=2, max_length=400)
    options: list[str] = Field(..., min_length=2, max_length=4)


class StudentFillBlankBankPublicSchema(StudentBaseExercisePublicSchema):
    """Archetype 3 (student-safe): template and bank without accepted_answers."""

    archetype: Literal["fill_blank_bank"] = "fill_blank_bank"
    sentence_template: str = Field(..., min_length=5, max_length=400)
    word_bank: list[str] = Field(default_factory=list, max_length=8)
    allow_free_typing: bool = False


class StudentWordUnscramblePublicSchema(StudentBaseExercisePublicSchema):
    """Archetype 4 (student-safe): scrambled tokens without accepted_sentences."""

    archetype: Literal["word_unscramble"] = "word_unscramble"
    scrambled_tokens: list[str] = Field(..., min_length=2, max_length=16)


class StudentBucketSortItemPublicSchema(BaseModel):
    """BucketSort card visible to student — strictly omits correct_bucket."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, max_length=120)


class StudentBucketSortPublicSchema(StudentBaseExercisePublicSchema):
    """Archetype 5 (student-safe): bucket labels and cards without correct_bucket."""

    archetype: Literal["bucket_sort"] = "bucket_sort"
    bucket_a_label: str = Field(..., min_length=1, max_length=100)
    bucket_b_label: str = Field(..., min_length=1, max_length=100)
    items: list[StudentBucketSortItemPublicSchema] = Field(
        ..., min_length=3, max_length=6
    )


class StudentClozeGapPublicSchema(BaseModel):
    """Cloze gap metadata visible to student — strictly omits accepted_answers."""

    model_config = ConfigDict(extra="forbid")

    gap_number: int = Field(..., ge=1)
    options: list[str] | None = None
    max_words: int = Field(default=3, ge=1, le=3)


class StudentShortTextClozePublicSchema(StudentBaseExercisePublicSchema):
    """Archetype 6 (student-safe): passage and gap placeholders without solutions."""

    archetype: Literal["short_text_cloze"] = "short_text_cloze"
    text: str = Field(..., min_length=5, max_length=2500)
    gaps: list[StudentClozeGapPublicSchema] = Field(..., min_length=1, max_length=10)


class StudentPhonicsSoundMatchPublicSchema(StudentBaseExercisePublicSchema):
    """Archetype 7 (student-safe): phoneme audio key & choices without correct index."""

    archetype: Literal["phonics_sound_match"] = "phonics_sound_match"
    target_phoneme: str = Field(..., min_length=1, max_length=40)
    audio_asset_key: str = Field(..., min_length=1, max_length=255)
    options: list[str] = Field(..., min_length=2, max_length=4)


StudentExercisePublicSchema = Annotated[
    StudentMultipleChoicePublicSchema
    | StudentDialogueResponsePublicSchema
    | StudentFillBlankBankPublicSchema
    | StudentWordUnscramblePublicSchema
    | StudentBucketSortPublicSchema
    | StudentShortTextClozePublicSchema
    | StudentPhonicsSoundMatchPublicSchema,
    Field(discriminator="archetype"),
]


class WeeklyDayProgressSchema(BaseModel):
    """Single day (Monday-Friday) status indicator in the student's weekly bar."""

    model_config = ConfigDict(extra="forbid")

    day_index: int = Field(..., ge=1, le=5)
    target_date: date
    pack_type: HomeworkPackKind
    status: HomeworkPackStatus | Literal["not_generated", "not_published"]
    completed_at: datetime | None = None


class StudentGamificationSummarySchema(BaseModel):
    """Effort-centered student gamification state (populated by HW-BE-04)."""

    model_config = ConfigDict(extra="forbid")

    current_streak: int = Field(default=0, ge=0)
    longest_streak: int = Field(default=0, ge=0)
    total_stars: int = Field(default=0, ge=0)
    badges: list[str] = Field(default_factory=list)


class FridayQuizTopicOutcomeSchema(BaseModel):
    """Per-concept mastery classification produced at Friday Mini-Quiz closure."""

    model_config = ConfigDict(extra="forbid")

    curriculum_item_id: uuid.UUID | None = None
    curriculum_item_code: str
    title: str
    accuracy_pct: float = Field(..., ge=0.0, le=100.0)
    correct_attempts: int = Field(..., ge=0)
    total_attempts: int = Field(..., ge=0)


class FridayQuizResultSchema(BaseModel):
    """Structured Friday Mini-Quiz summary for student, teacher, and family reports."""

    model_config = ConfigDict(extra="forbid")

    total_score_pct: float = Field(..., ge=0.0, le=100.0)
    correct_count: int = Field(..., ge=0)
    total_count: int = Field(..., ge=0)
    lo_que_dominas: list[FridayQuizTopicOutcomeSchema] = Field(default_factory=list)
    lo_que_repasar: list[FridayQuizTopicOutcomeSchema] = Field(default_factory=list)


class StudentHomeworkPackPublicSchema(BaseModel):
    """Student-facing active HomeworkPack — never leaks band or answer keys."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    pack_type: HomeworkPackKind
    day_index: int = Field(..., ge=1, le=30)
    target_date: date
    pack_title: str
    estimated_minutes: int = Field(..., gt=0)
    status: HomeworkPackStatus
    teacher_note: str | None = None
    due_date: date | None = None
    completed_at: datetime | None = None
    exercises: list[StudentExercisePublicSchema] = Field(default_factory=list)
    friday_quiz_result: FridayQuizResultSchema | None = None


class StudentHomeworkSessionResponse(BaseModel):
    """Complete student homework session payload for /session and /my-session."""

    model_config = ConfigDict(extra="forbid")

    student_first_name: str
    course_name: str
    level_code: str
    hint_language: Literal["es", "en", "bilingual"] = "es"
    age_min: int = Field(..., ge=3)
    age_max: int = Field(..., ge=3)
    session_minutes_target: int = Field(..., gt=0)
    week_start_date: date
    active_day_index: int = Field(..., ge=1, le=30)
    weekly_progress: list[WeeklyDayProgressSchema]
    gamification: StudentGamificationSummarySchema
    active_pack: StudentHomeworkPackPublicSchema | None = None
    reinforcement_packs: list[StudentHomeworkPackPublicSchema] = Field(
        default_factory=list
    )
    seasonal_packs: list[StudentHomeworkPackPublicSchema] = Field(
        default_factory=list
    )


class StudentAnswerPayload(BaseModel):
    """Typed student answer payload covering all 7 closed archetypes."""

    model_config = ConfigDict(extra="forbid")

    selected_option_index: int | None = Field(
        default=None,
        ge=0,
        description=(
            "Zero-based option index for multiple_choice, dialogue_response, "
            "or phonics_sound_match"
        ),
    )
    answer_text: str | None = Field(
        default=None,
        max_length=500,
        description="Text answer for fill_blank_bank or word_unscramble",
    )
    ordered_tokens: list[str] | None = Field(
        default=None,
        max_length=16,
        description="Tapped word tokens in order for word_unscramble",
    )
    assignments: dict[str, BucketKey] | None = Field(
        default=None,
        description="Card text -> 'A' | 'B' mapping for bucket_sort",
    )
    gap_answers: dict[str, str] | None = Field(
        default=None,
        description="Gap number ('1'..'n') -> answer text mapping for short_text_cloze",
    )


class HomeworkAnswerSubmitRequest(BaseModel):
    """Request body for POST /session/{token}/answer and /my-session/answer."""

    model_config = ConfigDict(extra="forbid")

    pack_id: uuid.UUID = Field(..., description="Target HomeworkPack UUID")
    exercise_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Exercise identifier within the pack",
    )
    answer: StudentAnswerPayload = Field(
        ...,
        description="Archetype-specific student response payload",
    )
    response_time_ms: int = Field(
        default=0,
        ge=0,
        le=3_600_000,
        description="Client-measured response latency in milliseconds",
    )


class BucketSortItemGradeSchema(BaseModel):
    """Per-item grading result returned for bucket_sort answers."""

    model_config = ConfigDict(extra="forbid")

    text: str
    selected_bucket: BucketKey | None = None
    is_correct: bool
    expected_bucket: BucketKey | None = None


class ClozeGapGradeSchema(BaseModel):
    """Per-gap grading result returned for short_text_cloze answers."""

    model_config = ConfigDict(extra="forbid")

    gap_number: int = Field(..., ge=1)
    submitted_answer: str
    is_correct: bool
    exceeded_max_words: bool = False
    expected_answers: list[str] | None = None


class HomeworkAnswerResultResponse(BaseModel):
    """Deterministic grading & gamification feedback returned to the student."""

    model_config = ConfigDict(extra="forbid")

    pack_id: uuid.UUID
    exercise_id: str
    attempt_number: int = Field(..., ge=1, le=3)
    max_attempts: int = Field(..., ge=1, le=3)
    is_correct: bool
    allow_retry: bool
    hint: str | None = None
    explanation: str | None = None
    system_message: str | None = None
    is_inertia_warning: bool = False
    feedback_message: str
    correct_answer: dict[str, Any] | None = None
    item_results: list[BucketSortItemGradeSchema] | None = None
    gap_results: list[ClozeGapGradeSchema] | None = None
    stars_earned: int = Field(..., ge=0)
    newly_unlocked_badges: list[str] = Field(default_factory=list)
    pack_status: HomeworkPackStatus
    pack_completed: bool
    completed_exercises_count: int = Field(..., ge=0)
    total_exercises_count: int = Field(..., ge=0)
    gamification: StudentGamificationSummarySchema
    friday_quiz_result: FridayQuizResultSchema | None = None


def sanitize_exercise_for_student(
    raw_exercise: ExerciseUnion | dict[str, Any],
) -> StudentExercisePublicSchema:
    """Convert an internal ExerciseUnion into a solution-free student schema."""
    exercise: ExerciseUnion = (
        ExerciseUnionAdapter.validate_python(raw_exercise)
        if isinstance(raw_exercise, dict)
        else raw_exercise
    )

    if isinstance(exercise, MultipleChoiceExercise):
        return StudentMultipleChoicePublicSchema(
            exercise_id=exercise.exercise_id,
            curriculum_item_code=exercise.curriculum_item_code,
            prompt=exercise.prompt,
            instruction_es=exercise.instruction_es,
            audio_text=exercise.audio_text,
            options=list(exercise.options),
        )

    if isinstance(exercise, DialogueResponseExercise):
        return StudentDialogueResponsePublicSchema(
            exercise_id=exercise.exercise_id,
            curriculum_item_code=exercise.curriculum_item_code,
            prompt=exercise.prompt,
            instruction_es=exercise.instruction_es,
            audio_text=exercise.audio_text,
            speaker_name=exercise.speaker_name,
            speaker_line=exercise.speaker_line,
            options=list(exercise.options),
        )

    if isinstance(exercise, FillBlankBankExercise):
        return StudentFillBlankBankPublicSchema(
            exercise_id=exercise.exercise_id,
            curriculum_item_code=exercise.curriculum_item_code,
            prompt=exercise.prompt,
            instruction_es=exercise.instruction_es,
            audio_text=exercise.audio_text,
            sentence_template=exercise.sentence_template,
            word_bank=list(exercise.word_bank),
            allow_free_typing=exercise.allow_free_typing,
        )

    if isinstance(exercise, WordUnscrambleExercise):
        return StudentWordUnscramblePublicSchema(
            exercise_id=exercise.exercise_id,
            curriculum_item_code=exercise.curriculum_item_code,
            prompt=exercise.prompt,
            instruction_es=exercise.instruction_es,
            audio_text=exercise.audio_text,
            scrambled_tokens=list(exercise.scrambled_tokens),
        )

    if isinstance(exercise, BucketSortExercise):
        return StudentBucketSortPublicSchema(
            exercise_id=exercise.exercise_id,
            curriculum_item_code=exercise.curriculum_item_code,
            prompt=exercise.prompt,
            instruction_es=exercise.instruction_es,
            audio_text=exercise.audio_text,
            bucket_a_label=exercise.bucket_a_label,
            bucket_b_label=exercise.bucket_b_label,
            items=[
                StudentBucketSortItemPublicSchema(text=item.text)
                for item in exercise.items
            ],
        )

    if isinstance(exercise, ShortTextClozeExercise):
        return StudentShortTextClozePublicSchema(
            exercise_id=exercise.exercise_id,
            curriculum_item_code=exercise.curriculum_item_code,
            prompt=exercise.prompt,
            instruction_es=exercise.instruction_es,
            audio_text=exercise.audio_text,
            text=exercise.text,
            gaps=[
                StudentClozeGapPublicSchema(
                    gap_number=gap.gap_number,
                    options=list(gap.options) if gap.options is not None else None,
                    max_words=gap.max_words,
                )
                for gap in exercise.gaps
            ],
        )

    if isinstance(exercise, PhonicsSoundMatchExercise):
        return StudentPhonicsSoundMatchPublicSchema(
            exercise_id=exercise.exercise_id,
            curriculum_item_code=exercise.curriculum_item_code,
            prompt=exercise.prompt,
            instruction_es=exercise.instruction_es,
            audio_text=exercise.audio_text,
            target_phoneme=exercise.target_phoneme,
            audio_asset_key=exercise.audio_asset_key,
            options=list(exercise.options),
        )

    raise ValueError(f"Unsupported exercise type: {type(exercise).__name__}")


def sanitize_pack_for_student(pack: HomeworkPack) -> StudentHomeworkPackPublicSchema:
    """Serialize a persisted HomeworkPack into a student-safe public DTO."""
    sanitized_exercises = [
        sanitize_exercise_for_student(raw_ex) for raw_ex in (pack.exercises_json or [])
    ]
    quiz_result = (
        FridayQuizResultSchema.model_validate(pack.quiz_result_json)
        if pack.quiz_result_json is not None
        else None
    )
    return StudentHomeworkPackPublicSchema(
        id=pack.id,
        pack_type=pack.pack_type,
        day_index=pack.day_index,
        target_date=pack.target_date,
        pack_title=pack.pack_title,
        estimated_minutes=pack.estimated_minutes,
        status=pack.status,
        teacher_note=pack.teacher_note,
        due_date=pack.due_date,
        completed_at=pack.completed_at,
        exercises=sanitized_exercises,
        friday_quiz_result=quiz_result,
    )
