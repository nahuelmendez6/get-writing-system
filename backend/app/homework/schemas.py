import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.homework.models import CurriculumItemType, UnitType, WeeklyLogStatus
from app.models.academic import EnrollmentStatus, LearningBand


class HomeworkModuleHealthResponse(BaseModel):
    """Health response confirming the isolated homework router is mounted."""

    module: str = Field(default="homework", description="Module identifier")
    status: str = Field(..., description="Operational status of the module")
    version: str = Field(..., description="Application version")
    timestamp: datetime = Field(..., description="UTC timestamp of health check")


class CurriculumItemSchema(BaseModel):
    """Serialized representation of a CurriculumItem."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    unit_id: uuid.UUID
    code: str
    title: str
    item_type: CurriculumItemType
    target_content: dict[str, Any]
    common_traps: list[Any]
    scaffolding_rules: dict[str, Any]
    few_shot_examples: list[Any]
    recycles_item_codes: list[str]
    sort_order: int
    version: int
    created_at: datetime
    updated_at: datetime


class ItemCoveredWeekSchema(BaseModel):
    """Reference to a previous weekly log in which a curriculum item was marked."""

    weekly_log_id: uuid.UUID
    week_start_date: date
    status: WeeklyLogStatus


class CurriculumItemTreeSchema(CurriculumItemSchema):
    """CurriculumItem enriched with prior week coverage for a specific course."""

    covered_weeks: list[ItemCoveredWeekSchema] = Field(
        default_factory=list,
        description="Previous weeks in which this item was logged for the course",
    )


class CurriculumUnitSchema(BaseModel):
    """Serialized representation of a CurriculumUnit with ordered items."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    profile_id: uuid.UUID
    code: str
    title: str
    unit_type: UnitType
    term: int = Field(..., ge=1, le=4)
    season_tag: str | None = None
    sort_order: int
    paired_unit_code: str | None = None
    items: list[CurriculumItemSchema] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class CurriculumUnitTreeSchema(BaseModel):
    """CurriculumUnit node in a course-annotated curriculum tree."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    profile_id: uuid.UUID
    code: str
    title: str
    unit_type: UnitType
    term: int = Field(..., ge=1, le=4)
    season_tag: str | None = None
    sort_order: int
    paired_unit_code: str | None = None
    items: list[CurriculumItemTreeSchema] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class CurriculumProfileSummarySchema(BaseModel):
    """Lightweight representation of a CurriculumProfile without nested units."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    age_min: int = Field(..., ge=3)
    age_max: int = Field(..., ge=3)
    cefr_level: str
    session_minutes_target: int = Field(..., gt=0)
    exercises_per_daily_pack: int = Field(..., gt=0)
    exercises_per_friday_quiz: int = Field(..., gt=0)
    allowed_archetypes: list[str] = Field(default_factory=list)
    band_defaults: dict[str, Any] = Field(default_factory=dict)
    tone_guidelines: str = ""
    created_at: datetime
    updated_at: datetime


class CurriculumProfileSchema(CurriculumProfileSummarySchema):
    """Serialized representation of a multi-level CurriculumProfile."""

    units: list[CurriculumUnitSchema] = Field(default_factory=list)


class CurriculumProfileTreeSchema(CurriculumProfileSummarySchema):
    """Complete ordered curriculum tree (units -> items) with optional coverage."""

    units: list[CurriculumUnitTreeSchema] = Field(default_factory=list)


class WeeklyClassLogSchema(BaseModel):
    """Serialized representation of a teacher's WeeklyClassLog."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    course_id: uuid.UUID
    teacher_id: uuid.UUID
    week_start_date: date
    curriculum_item_ids: list[uuid.UUID] = Field(default_factory=list)
    teacher_notes: str | None = None
    status: WeeklyLogStatus
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class WeeklyClassLogCreateRequest(BaseModel):
    """Payload to create a draft WeeklyClassLog for a course and week."""

    course_id: uuid.UUID = Field(..., description="Target course UUID")
    week_start_date: date = Field(..., description="Monday date of the target week")
    curriculum_item_ids: list[uuid.UUID] = Field(
        default_factory=list,
        description="Selected curriculum item UUIDs covered during the week",
    )
    teacher_notes: str | None = Field(
        default=None,
        max_length=2000,
        description="Optional weekly pedagogical focus or common class errors",
    )


class WeeklyClassLogUpdateRequest(BaseModel):
    """Payload for partial/controlled updates to a WeeklyClassLog."""

    curriculum_item_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="Replacement list of curriculum item UUIDs",
    )
    teacher_notes: str | None = Field(
        default=None,
        max_length=2000,
        description="Updated teacher notes (explicit null clears notes)",
    )


class WeeklyClassLogPublishResponse(WeeklyClassLogSchema):
    """Response returned when a WeeklyClassLog is published."""

    generation_hook_dispatched: bool = Field(
        default=False,
        description=(
            "Indicates whether the asynchronous pack-generation hook was dispatched "
            "(wired to Celery in HW-BE-03)."
        ),
    )


class CourseEnrollmentPublicSchema(BaseModel):
    """Public/student-safe enrollment schema — NEVER exposes learning_band."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    course_id: uuid.UUID
    student_id: uuid.UUID
    status: EnrollmentStatus
    created_at: datetime
    updated_at: datetime


class CourseEnrollmentTeacherSchema(CourseEnrollmentPublicSchema):
    """Private teacher/admin enrollment schema exposing learning_band."""

    learning_band: LearningBand


class LearningBandUpdateRequest(BaseModel):
    """Private teacher/admin payload to update a student's learning_band."""

    learning_band: LearningBand = Field(
        ...,
        description="Private pedagogical band (support | core | plus)",
    )


class CourseRosterStudentSchema(BaseModel):
    """Private roster entry for ADMIN / assigned TEACHER with learning_band."""

    enrollment_id: uuid.UUID
    course_id: uuid.UUID
    student_id: uuid.UUID
    first_name: str
    full_name: str
    status: EnrollmentStatus
    learning_band: LearningBand
    updated_at: datetime


class CourseRosterResponse(BaseModel):
    """Private course roster listing students and their learning bands."""

    course_id: uuid.UUID
    course_code: str
    course_name: str
    curriculum_profile_id: uuid.UUID | None = None
    students: list[CourseRosterStudentSchema] = Field(default_factory=list)


# Re-export HW-AI-01 closed-archetype contracts (decoupled from ai_service)
from app.homework.exercise_schemas import (  # noqa: E402
    BaseExercise,
    BucketKey,
    BucketSortExercise,
    BucketSortItem,
    ClozeGap,
    CurriculumItemPromptContext,
    DialogueResponseExercise,
    DifficultyBand,
    ExerciseUnion,
    ExerciseUnionAdapter,
    FamilySummaryOutput,
    FamilySummaryRequest,
    FillBlankBankExercise,
    HomeworkArchetype,
    HomeworkGenerationRequest,
    HomeworkPackOutput,
    HomeworkPackType,
    HomeworkProfileContext,
    HomeworkTokenUsage,
    MultipleChoiceExercise,
    PhonicsSoundMatchExercise,
    ShortTextClozeExercise,
    WordUnscrambleExercise,
)

# Re-export HW-BE-06 teacher monitoring, Mirror View & family report schemas
from app.homework.monitoring_schemas import (  # noqa: E402
    CourseDashboardStudentRowSchema,
    CourseHomeworkDashboardResponse,
    DashboardDayCellSchema,
    FamilySummaryBlocksSchema,
    MirrorAttemptSchema,
    MirrorConceptMasterySchema,
    MirrorPackSchema,
    PublicFamilyReportResponse,
    StudentMirrorViewResponse,
    StudentWeeklyLinkResponse,
    TeacherAlertSchema,
    WeeklyFamilySummarySendRequest,
    WeeklyFamilySummarySendResponse,
    WeeklyFamilySummaryTeacherSchema,
    WeeklyFamilySummaryUpdateRequest,
)

# Re-export HW-BE-03 / HW-BE-04 / HW-BE-05 student-safe session & answer schemas
from app.homework.student_schemas import (  # noqa: E402
    BucketSortItemGradeSchema,
    ClozeGapGradeSchema,
    FridayQuizResultSchema,
    FridayQuizTopicOutcomeSchema,
    HomeworkAnswerResultResponse,
    HomeworkAnswerSubmitRequest,
    StudentAnswerPayload,
    StudentBaseExercisePublicSchema,
    StudentBucketSortItemPublicSchema,
    StudentBucketSortPublicSchema,
    StudentClozeGapPublicSchema,
    StudentDialogueResponsePublicSchema,
    StudentExercisePublicSchema,
    StudentFillBlankBankPublicSchema,
    StudentGamificationSummarySchema,
    StudentHomeworkPackPublicSchema,
    StudentHomeworkSessionResponse,
    StudentMultipleChoicePublicSchema,
    StudentPhonicsSoundMatchPublicSchema,
    StudentShortTextClozePublicSchema,
    StudentWordUnscramblePublicSchema,
    WeeklyDayProgressSchema,
    sanitize_exercise_for_student,
    sanitize_pack_for_student,
)

__all__ = [
    "HomeworkModuleHealthResponse",
    "CurriculumItemSchema",
    "ItemCoveredWeekSchema",
    "CurriculumItemTreeSchema",
    "CurriculumUnitSchema",
    "CurriculumUnitTreeSchema",
    "CurriculumProfileSummarySchema",
    "CurriculumProfileSchema",
    "CurriculumProfileTreeSchema",
    "WeeklyClassLogSchema",
    "WeeklyClassLogCreateRequest",
    "WeeklyClassLogUpdateRequest",
    "WeeklyClassLogPublishResponse",
    "CourseEnrollmentPublicSchema",
    "CourseEnrollmentTeacherSchema",
    "LearningBandUpdateRequest",
    "CourseRosterStudentSchema",
    "CourseRosterResponse",
    "HomeworkArchetype",
    "DifficultyBand",
    "HomeworkPackType",
    "BucketKey",
    "BaseExercise",
    "MultipleChoiceExercise",
    "DialogueResponseExercise",
    "FillBlankBankExercise",
    "WordUnscrambleExercise",
    "BucketSortItem",
    "BucketSortExercise",
    "ClozeGap",
    "ShortTextClozeExercise",
    "PhonicsSoundMatchExercise",
    "ExerciseUnion",
    "ExerciseUnionAdapter",
    "HomeworkProfileContext",
    "CurriculumItemPromptContext",
    "HomeworkGenerationRequest",
    "HomeworkTokenUsage",
    "HomeworkPackOutput",
    "FamilySummaryRequest",
    "FamilySummaryOutput",
    "StudentBaseExercisePublicSchema",
    "StudentMultipleChoicePublicSchema",
    "StudentDialogueResponsePublicSchema",
    "StudentFillBlankBankPublicSchema",
    "StudentWordUnscramblePublicSchema",
    "StudentBucketSortItemPublicSchema",
    "StudentBucketSortPublicSchema",
    "StudentClozeGapPublicSchema",
    "StudentShortTextClozePublicSchema",
    "StudentPhonicsSoundMatchPublicSchema",
    "StudentExercisePublicSchema",
    "WeeklyDayProgressSchema",
    "StudentGamificationSummarySchema",
    "StudentHomeworkPackPublicSchema",
    "StudentHomeworkSessionResponse",
    "StudentAnswerPayload",
    "HomeworkAnswerSubmitRequest",
    "BucketSortItemGradeSchema",
    "ClozeGapGradeSchema",
    "FridayQuizTopicOutcomeSchema",
    "FridayQuizResultSchema",
    "HomeworkAnswerResultResponse",
    "sanitize_exercise_for_student",
    "sanitize_pack_for_student",
    "TeacherAlertSchema",
    "DashboardDayCellSchema",
    "CourseDashboardStudentRowSchema",
    "CourseHomeworkDashboardResponse",
    "MirrorAttemptSchema",
    "MirrorPackSchema",
    "MirrorConceptMasterySchema",
    "StudentMirrorViewResponse",
    "FamilySummaryBlocksSchema",
    "WeeklyFamilySummaryTeacherSchema",
    "WeeklyFamilySummaryUpdateRequest",
    "WeeklyFamilySummarySendRequest",
    "WeeklyFamilySummarySendResponse",
    "PublicFamilyReportResponse",
    "StudentWeeklyLinkResponse",
]
