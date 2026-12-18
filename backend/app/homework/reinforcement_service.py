"""Targeted individual reinforcement pack generation and listing (Phase 3)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, NotFoundError
from app.homework.ai_client import (
    HomeworkAIClientProtocol,
    HomeworkAIServiceClient,
    HomeworkAIServiceError,
)
from app.homework.exercise_schemas import (
    HomeworkArchetype,
    HomeworkPackOutput,
    HomeworkTokenUsage,
    MultipleChoiceExercise,
)
from app.homework.models import (
    CurriculumItem,
    CurriculumProfile,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
)
from app.homework.pack_service import (
    HomeworkPackGenerationService,
    build_generation_request,
)
from app.homework.repositories import CourseHomeworkRepository, CurriculumRepository
from app.homework.services import HomeworkCurriculumService
from app.models.academic import Course, LearningBand, User


class ReinforcementCreateRequest(BaseModel):
    """Teacher/Admin payload to send targeted reinforcement exercises to 1 student."""

    model_config = ConfigDict(extra="forbid")

    curriculum_item_ids: list[uuid.UUID] = Field(
        ...,
        min_length=1,
        max_length=5,
        description="1 to 5 curriculum item UUIDs to reinforce for this student",
    )
    exercise_count: int = Field(
        default=3,
        ge=1,
        le=8,
        description="Number of targeted exercises in the reinforcement pack (1-8)",
    )
    teacher_note: str | None = Field(
        default=None,
        max_length=1000,
        description="Optional encouraging note from the teacher shown to the student",
    )
    due_date: date | None = None

    @field_validator("teacher_note")
    @classmethod
    def _strip_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ReinforcementPackSummarySchema(BaseModel):
    """Teacher-facing summary of an individual reinforcement pack."""

    id: uuid.UUID
    course_id: uuid.UUID
    student_id: uuid.UUID
    pack_title: str
    status: HomeworkPackStatus
    exercise_count: int
    teacher_note: str | None = None
    due_date: date | None = None
    target_date: date
    created_at: datetime
    completed_at: datetime | None = None


def _build_local_fallback_reinforcement_output(
    *,
    items: list[CurriculumItem],
    profile: CurriculumProfile,
    band: LearningBand,
    exercise_count: int,
) -> HomeworkPackOutput:
    """Deterministic local fallback if ai_service is offline during local dev."""
    use_es = profile.hint_language in ("es", "bilingual")
    exercises: list[Any] = []
    for idx in range(exercise_count):
        item = items[idx % len(items)]
        vocab = item.target_content.get("vocabulary") if isinstance(item.target_content, dict) else None
        words = [str(w).strip() for w in vocab if str(w).strip()] if isinstance(vocab, list) else []
        target_word = words[idx % len(words)] if words else item.title.split(":")[0].strip()[:30]
        distractors = [w for w in words if w.lower() != target_word.lower()]
        for fb in ("Monday", "biscuits", "umbrella", "timetable", "football"):
            if fb.lower() != target_word.lower() and fb not in distractors:
                distractors.append(fb)
        options = [target_word, *distractors[:3]]
        exercises.append(
            MultipleChoiceExercise(
                exercise_id=f"reinf-{idx + 1}",
                curriculum_item_code=item.code,
                difficulty_band=band.value,  # type: ignore[arg-type]
                prompt=f"Reinforcement {idx + 1}: Choose the right option for '{item.title}'.",
                instruction_es=(
                    "Read carefully and choose the option that matches what you studied in class."
                    if use_es
                    else None
                ),
                hint=(
                    f"Look carefully at the main rule for '{item.title}' before choosing."
                    if use_es
                    else f"Think carefully about the rule for '{item.title}'."
                ),
                explanation=(
                    f"The correct answer is '{target_word}' because it matches '{item.title}'."
                    if use_es
                    else f"'{target_word}' matches the target rule in '{item.title}'."
                ),
                positive_feedback="Great reinforcement work!",
                options=options,
                correct_option_index=0,
            )
        )
    return HomeworkPackOutput(
        pack_title=f"Personalised reinforcement · {items[0].title[:60]}",
        estimated_minutes=max(3, exercise_count * 2),
        exercises=exercises,
        model_used="local-reinforcement-fallback",
        prompt_version="hw_gen_v1.1",
        token_usage=HomeworkTokenUsage(
            input_tokens=0,
            output_tokens=0,
            total_tokens=0,
            estimated_cost_eur=0.0,
            estimated_cost_usd=0.0,
        ),
    )


class HomeworkReinforcementService:
    """Orchestrates teacher-assigned targeted reinforcement packs for individual students."""

    @classmethod
    async def create_reinforcement_for_student(
        cls,
        db: AsyncSession,
        *,
        course_id: uuid.UUID,
        student_id: uuid.UUID,
        payload: ReinforcementCreateRequest,
        current_user: User,
        ai_client: HomeworkAIClientProtocol | None = None,
    ) -> ReinforcementPackSummarySchema:
        """Generate and assign a personalized reinforcement pack to one student."""
        course: Course = await HomeworkCurriculumService.assert_course_access(
            db, course_id=course_id, current_user=current_user
        )
        if course.curriculum_profile_id is None:
            raise BadRequestError(
                message="The course does not have a curriculum profile assigned.",
                error_code="COURSE_MISSING_PROFILE",
            )
        profile = (
            await db.execute(
                select(CurriculumProfile).where(
                    CurriculumProfile.id == course.curriculum_profile_id
                )
            )
        ).scalar_one_or_none()
        if profile is None:
            raise BadRequestError(
                message="The course curriculum profile does not exist.",
                error_code="COURSE_MISSING_PROFILE",
            )

        enrollment = await CourseHomeworkRepository.get_enrollment(
            db, course_id=course_id, student_id=student_id
        )
        if enrollment is None:
            raise NotFoundError(
                message="The student is not enrolled in this course.",
                details={"course_id": str(course_id), "student_id": str(student_id)},
            )

        unique_item_ids = list(dict.fromkeys(payload.curriculum_item_ids))
        items = await CurriculumRepository.get_items_by_ids(db, unique_item_ids)
        if len(items) != len(unique_item_ids):
            raise NotFoundError(
                message="One or more selected curriculum items do not exist."
            )

        gen_request = build_generation_request(
            profile=profile,
            weekly_items=items,
            srs_review_items=[],
            difficulty_band=enrollment.learning_band,
            pack_type="reinforcement",
            teacher_notes=payload.teacher_note,
        )
        # Override exercise_count with the teacher's exact requested count (1-8)
        gen_request = gen_request.model_copy(
            update={"exercise_count": payload.exercise_count}
        )

        client: HomeworkAIClientProtocol = ai_client or HomeworkAIServiceClient()
        try:
            output = await client.generate_pack(gen_request)
            await HomeworkPackGenerationService._record_be14_usage(
                db,
                output=output,
                weekly_log_id=course.id,
                band=enrollment.learning_band,
                day_index=1,
                pack_type="reinforcement",
            )
        except HomeworkAIServiceError:
            # Resilient local fallback so teacher reinforcement never fails offline
            output = _build_local_fallback_reinforcement_output(
                items=items,
                profile=profile,
                band=enrollment.learning_band,
                exercise_count=payload.exercise_count,
            )

        today = datetime.now(UTC).date()
        pack = HomeworkPack(
            student_id=student_id,
            weekly_log_id=None,
            course_id=course.id,
            assignment_source="reinforcement",
            assigned_by_teacher_id=current_user.id,
            teacher_note=payload.teacher_note,
            due_date=payload.due_date,
            pack_type=HomeworkPackKind.REINFORCEMENT,
            day_index=1,
            target_date=today,
            band_snapshot=enrollment.learning_band,
            pack_title=output.pack_title or f"Reinforcement · {items[0].title[:60]}",
            estimated_minutes=output.estimated_minutes,
            exercises_json=[
                ex.model_dump(mode="json") for ex in output.exercises
            ],
            prompt_version=output.prompt_version,
            model_used=output.model_used,
            token_usage_json=output.token_usage.model_dump(mode="json"),
            status=HomeworkPackStatus.READY,
        )
        db.add(pack)
        await db.commit()
        await db.refresh(pack)

        return ReinforcementPackSummarySchema(
            id=pack.id,
            course_id=course.id,
            student_id=pack.student_id,
            pack_title=pack.pack_title,
            status=pack.status,
            exercise_count=len(pack.exercises_json or []),
            teacher_note=pack.teacher_note,
            due_date=pack.due_date,
            target_date=pack.target_date,
            created_at=pack.created_at,
            completed_at=pack.completed_at,
        )

    @classmethod
    async def list_student_reinforcements(
        cls,
        db: AsyncSession,
        *,
        course_id: uuid.UUID,
        student_id: uuid.UUID,
        current_user: User,
    ) -> list[ReinforcementPackSummarySchema]:
        """List targeted reinforcement packs sent to a student in a course."""
        await HomeworkCurriculumService.assert_course_access(
            db, course_id=course_id, current_user=current_user
        )
        stmt = (
            select(HomeworkPack)
            .where(
                HomeworkPack.course_id == course_id,
                HomeworkPack.student_id == student_id,
                HomeworkPack.pack_type == HomeworkPackKind.REINFORCEMENT,
            )
            .order_by(HomeworkPack.created_at.desc())
        )
        packs = list((await db.execute(stmt)).scalars().all())
        return [
            ReinforcementPackSummarySchema(
                id=p.id,
                course_id=course_id,
                student_id=p.student_id,
                pack_title=p.pack_title,
                status=p.status,
                exercise_count=len(p.exercises_json or []),
                teacher_note=p.teacher_note,
                due_date=p.due_date,
                target_date=p.target_date,
                created_at=p.created_at,
                completed_at=p.completed_at,
            )
            for p in packs
        ]
