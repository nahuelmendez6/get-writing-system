"""Async homework pack generation, token issuance, and controlled fallback (HW-BE-03).

Handles:
- Zero-PII cryptographic WeeklyAccessToken generation (SHA-256 stored in DB).
- Idempotent Day-1 pack generation across active course enrollments with
  per-band AI output reuse when students share an SRS signature (~60% savings).
- BE-14 token usage recording via ConsumptionManager.
- Controlled fallback generation when a student opens a day without a pregenerated pack.
"""

import hashlib
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Literal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.consumption import ConsumptionManager
from app.core.logging import logger
from app.homework.ai_client import (
    HomeworkAIClientProtocol,
    HomeworkAIServiceClient,
    HomeworkAIServiceError,
)
from app.homework.exercise_schemas import (
    CurriculumItemPromptContext,
    DifficultyBand,
    HomeworkArchetype,
    HomeworkGenerationRequest,
    HomeworkPackOutput,
    HomeworkPackType,
    HomeworkProfileContext,
)
from app.homework.models import (
    CurriculumItem,
    CurriculumProfile,
    HomeworkPack,
    HomeworkPackKind,
    HomeworkPackStatus,
    WeeklyAccessToken,
    WeeklyClassLog,
    WeeklyLogStatus,
)
from app.homework.repositories import (
    CourseHomeworkRepository,
    CurriculumRepository,
    HomeworkPackRepository,
    WeeklyAccessTokenRepository,
    WeeklyClassLogRepository,
)
from app.homework.srs_service import SRSSelectorService
from app.models.academic import Course, LearningBand
from app.schemas.consumption import TokenUsageCreate

READY_OR_DONE_STATUSES: frozenset[HomeworkPackStatus] = frozenset(
    {
        HomeworkPackStatus.READY,
        HomeworkPackStatus.IN_PROGRESS,
        HomeworkPackStatus.COMPLETED,
    }
)


def generate_raw_access_token() -> str:
    """Generate a high-entropy URL-safe weekly access token containing zero PII."""
    return secrets.token_urlsafe(32)


def hash_access_token(raw_token: str) -> str:
    """Compute canonical SHA-256 hex digest persisted in weekly_access_tokens."""
    return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. from SQLite) to UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def compute_token_expiry(week_start_date: date) -> datetime:
    """Compute token expiration 7-10 days out covering the full target week."""
    ttl_days = max(7, min(settings.HOMEWORK_TOKEN_TTL_DAYS, 10))
    now = datetime.now(UTC)
    week_start_dt = datetime.combine(week_start_date, time(0, 0), tzinfo=UTC)
    anchor = week_start_dt if week_start_dt > now else now
    return anchor + timedelta(days=ttl_days)


def compute_day_index_for_date(
    week_start_date: date,
    reference_date: date | None = None,
) -> int:
    """Resolve active Monday-Friday day_index (1..5) clamped cleanly into [1, 5]."""
    today = reference_date or datetime.now(UTC).date()
    delta_days = (today - week_start_date).days
    if delta_days <= 0:
        return 1
    if delta_days >= 4:
        return 5
    return delta_days + 1


def resolve_items_for_day(
    weekly_log: WeeklyClassLog,
    day_index: int,
) -> list[CurriculumItem]:
    """Resolve ordered deduplicated CurriculumItems applicable to ``day_index`` (1..5).

    - Day 5 (Friday Mini-Quiz): union of all items logged across the week
      (day-5 items + week-level items + Mon-Thu items) so the quiz assesses
      everything covered during the week.
    - Days 1..4: day-specific items + week-level items (``day_index is None``).
      If no day-specific items exist, uses week-level items, falling back to
      all items logged in the week if only other days have items.
    """
    week_level: list[CurriculumItem] = []
    day_specific: list[CurriculumItem] = []
    all_items: list[CurriculumItem] = []

    for link in weekly_log.log_items:
        item = link.curriculum_item
        if item is None:
            continue
        all_items.append(item)
        if link.day_index is None:
            week_level.append(item)
        elif link.day_index == day_index:
            day_specific.append(item)

    def _dedup(items: list[CurriculumItem]) -> list[CurriculumItem]:
        seen: set[uuid.UUID] = set()
        out: list[CurriculumItem] = []
        for item in items:
            if item.id not in seen:
                seen.add(item.id)
                out.append(item)
        return out

    if day_index == 5:
        return _dedup([*day_specific, *week_level, *all_items])
    if day_specific:
        return _dedup([*day_specific, *week_level])
    if week_level:
        return _dedup(week_level)
    return _dedup(all_items)


def resolve_teacher_notes_for_day(
    weekly_log: WeeklyClassLog,
    day_index: int,
) -> str | None:
    """Combine optional weekly teacher_notes with optional per-day focus note."""
    weekly_note = (weekly_log.teacher_notes or "").strip()
    daily_note = (weekly_log.day_notes.get(day_index) or "").strip()
    if weekly_note and daily_note:
        return f"{weekly_note}\n\nFoco del día: {daily_note}"
    if daily_note:
        return daily_note
    return weekly_note or None


def _infer_provider_from_model(model_name: str) -> str:
    normalized = model_name.strip().lower()
    if "mock" in normalized:
        return "mock"
    if "gemini" in normalized:
        return "gemini"
    if "claude" in normalized:
        return "anthropic"
    if "gpt" in normalized or "o1" in normalized or "o3" in normalized:
        return "openai"
    return "ai_service"


def _item_to_prompt_context(item: CurriculumItem) -> CurriculumItemPromptContext:
    item_type_literal: Literal[
        "vocabulary",
        "grammar",
        "phonics",
        "bridging",
        "reading_writing",
        "listening",
    ] = item.item_type.value
    return CurriculumItemPromptContext(
        code=item.code,
        title=item.title,
        item_type=item_type_literal,
        target_content=dict(item.target_content or {}),
        common_traps=list(item.common_traps or []),
        scaffolding_rules=dict(item.scaffolding_rules or {}),
        few_shot_examples=list(item.few_shot_examples or []),
        recycles_item_codes=list(item.recycles_item_codes or []),
    )


def _profile_to_context(profile: CurriculumProfile) -> HomeworkProfileContext:
    archetypes: list[HomeworkArchetype] = []
    seen: set[HomeworkArchetype] = set()
    for raw_arch in profile.allowed_archetypes:
        parsed = HomeworkArchetype(raw_arch)
        if parsed not in seen:
            seen.add(parsed)
            archetypes.append(parsed)
    if not archetypes:
        archetypes = [HomeworkArchetype.MULTIPLE_CHOICE]

    hint_lang: Literal["es", "en", "bilingual"] = (
        profile.hint_language  # type: ignore[assignment]
        if profile.hint_language in ("es", "en", "bilingual")
        else "es"
    )
    return HomeworkProfileContext(
        code=profile.code,
        name=profile.name,
        age_min=profile.age_min,
        age_max=profile.age_max,
        cefr_level=profile.cefr_level,
        hint_language=hint_lang,
        session_minutes_target=profile.session_minutes_target,
        allowed_archetypes=archetypes,
        band_defaults=dict(profile.band_defaults or {}),
        tone_guidelines=profile.tone_guidelines or "",
    )


def build_generation_request(
    *,
    profile: CurriculumProfile,
    weekly_items: list[CurriculumItem],
    srs_review_items: list[CurriculumItem],
    difficulty_band: LearningBand,
    pack_type: HomeworkPackType,
    teacher_notes: str | None = None,
    previous_prompts_to_avoid: list[str] | None = None,
) -> HomeworkGenerationRequest:
    """Build a strictly zero-PII HomeworkGenerationRequest for ai_service."""
    exercise_count = (
        profile.exercises_per_friday_quiz
        if pack_type == "friday_quiz"
        else profile.exercises_per_daily_pack
    )
    exercise_count = max(1, min(exercise_count, 15))

    weekly_contexts = [_item_to_prompt_context(item) for item in weekly_items]
    seen_srs_codes: set[str] = set()
    srs_contexts: list[CurriculumItemPromptContext] = []
    for item in srs_review_items:
        if item.code not in seen_srs_codes:
            seen_srs_codes.add(item.code)
            srs_contexts.append(_item_to_prompt_context(item))

    band_literal: DifficultyBand = difficulty_band.value
    return HomeworkGenerationRequest(
        profile=_profile_to_context(profile),
        pack_type=pack_type,
        difficulty_band=band_literal,
        weekly_items=weekly_contexts,
        srs_review_items=srs_contexts,
        teacher_notes=teacher_notes,
        previous_prompts_to_avoid=list(previous_prompts_to_avoid or []),
        exercise_count=exercise_count,
    )


@dataclass
class WeeklyPackBatchResult:
    """Structured non-PII execution report for generate_initial_weekly_packs."""

    weekly_log_id: str
    status: str
    students_total: int = 0
    tokens_created: int = 0
    tokens_reused: int = 0
    packs_created: int = 0
    packs_skipped_existing: int = 0
    packs_failed: int = 0
    ai_calls_made: int = 0
    ai_calls_reused: int = 0
    issued_tokens: dict[str, str] = field(default_factory=dict)

    def to_summary_dict(self) -> dict[str, Any]:
        """Return safe non-secret task summary for Celery result backend and logs."""
        return {
            "weekly_log_id": self.weekly_log_id,
            "status": self.status,
            "students_total": self.students_total,
            "tokens_created": self.tokens_created,
            "tokens_reused": self.tokens_reused,
            "packs_created": self.packs_created,
            "packs_skipped_existing": self.packs_skipped_existing,
            "packs_failed": self.packs_failed,
            "ai_calls_made": self.ai_calls_made,
            "ai_calls_reused": self.ai_calls_reused,
        }


class HomeworkPackGenerationService:
    """Orchestrates weekly tokens, band-shared AI generation, and fallback packs."""

    @staticmethod
    async def resolve_recycled_srs_items(
        db: AsyncSession,
        weekly_items: list[CurriculumItem],
        *,
        limit: int = 3,
    ) -> list[CurriculumItem]:
        """Resolve baseline recycled review items from weekly items' metadata."""
        weekly_codes = {item.code for item in weekly_items}
        candidate_codes: list[str] = []
        seen: set[str] = set()
        for item in weekly_items:
            for code in item.recycles_item_codes or []:
                if code not in weekly_codes and code not in seen:
                    seen.add(code)
                    candidate_codes.append(code)
                if len(candidate_codes) >= limit:
                    break
            if len(candidate_codes) >= limit:
                break

        if not candidate_codes:
            return []

        fetched = await CurriculumRepository.get_items_by_codes(db, candidate_codes)
        by_code = {item.code: item for item in fetched}
        return [by_code[code] for code in candidate_codes if code in by_code]

    @staticmethod
    async def ensure_weekly_access_token(
        db: AsyncSession,
        *,
        weekly_log_id: uuid.UUID,
        student_id: uuid.UUID,
        week_start_date: date,
    ) -> tuple[WeeklyAccessToken, str | None]:
        """Idempotently ensure a WeeklyAccessToken exists for (weekly_log, student).

        Returns ``(record, raw_token)`` where ``raw_token`` is populated only when
        a brand-new token is created (never recoverable afterwards from SHA-256).
        """
        existing = await WeeklyAccessTokenRepository.get_by_log_and_student(
            db,
            weekly_log_id=weekly_log_id,
            student_id=student_id,
        )
        if existing is not None:
            return existing, None

        raw_token = generate_raw_access_token()
        token_hash = hash_access_token(raw_token)
        expires_at = compute_token_expiry(week_start_date)

        try:
            async with db.begin_nested():
                created = await WeeklyAccessTokenRepository.create_token(
                    db,
                    student_id=student_id,
                    weekly_log_id=weekly_log_id,
                    token_hash=token_hash,
                    expires_at=expires_at,
                )
            return created, raw_token
        except IntegrityError:
            # Concurrent worker created the token first — fetch idempotently
            existing_after = await WeeklyAccessTokenRepository.get_by_log_and_student(
                db,
                weekly_log_id=weekly_log_id,
                student_id=student_id,
            )
            if existing_after is None:
                raise
            return existing_after, None

    @staticmethod
    async def _record_be14_usage(
        db: AsyncSession,
        *,
        output: HomeworkPackOutput,
        weekly_log_id: uuid.UUID,
        band: LearningBand,
        day_index: int,
        pack_type: HomeworkPackType,
    ) -> None:
        """Record BE-14 token usage for an actual ai_service generation call."""
        usage = output.token_usage
        usage_in = TokenUsageCreate(
            submission_id=None,
            operation_type="homework_pack_generation",
            provider=_infer_provider_from_model(output.model_used),
            model_name=output.model_used,
            prompt_tokens=usage.input_tokens,
            completion_tokens=usage.output_tokens,
            total_tokens=usage.total_tokens,
            estimated_cost_usd=usage.estimated_cost_usd,
            metadata_json={
                "weekly_log_id": str(weekly_log_id),
                "band": band.value,
                "day_index": day_index,
                "pack_type": pack_type,
                "prompt_version": output.prompt_version,
                "estimated_cost_eur": usage.estimated_cost_eur,
            },
        )
        try:
            await ConsumptionManager.record_usage(db, usage_in)
        except Exception as exc:  # pragma: no cover - defensive logging
            logger.warning(
                "Failed to record BE-14 token usage for homework pack",
                extra={
                    "weekly_log_id": str(weekly_log_id),
                    "error_type": type(exc).__name__,
                },
            )

    @staticmethod
    async def _upsert_pack_from_output(
        db: AsyncSession,
        *,
        existing: HomeworkPack | None,
        weekly_log_id: uuid.UUID,
        student_id: uuid.UUID,
        day_index: int,
        target_date: date,
        pack_type: HomeworkPackKind,
        band_snapshot: LearningBand,
        output: HomeworkPackOutput,
    ) -> HomeworkPack:
        exercises_payload = [
            exercise.model_dump(mode="json") for exercise in output.exercises
        ]
        token_usage_payload = output.token_usage.model_dump(mode="json")

        if existing is not None:
            existing.pack_type = pack_type
            existing.target_date = target_date
            existing.band_snapshot = band_snapshot
            existing.pack_title = output.pack_title
            existing.estimated_minutes = output.estimated_minutes
            existing.exercises_json = exercises_payload
            existing.prompt_version = output.prompt_version
            existing.model_used = output.model_used
            existing.token_usage_json = token_usage_payload
            existing.error_message = None
            existing.status = HomeworkPackStatus.READY
            await db.flush()
            return existing

        try:
            async with db.begin_nested():
                return await HomeworkPackRepository.create_pack(
                    db,
                    student_id=student_id,
                    weekly_log_id=weekly_log_id,
                    pack_type=pack_type,
                    day_index=day_index,
                    target_date=target_date,
                    band_snapshot=band_snapshot,
                    pack_title=output.pack_title,
                    estimated_minutes=output.estimated_minutes,
                    exercises_json=exercises_payload,
                    prompt_version=output.prompt_version,
                    model_used=output.model_used,
                    token_usage_json=token_usage_payload,
                    error_message=None,
                    status=HomeworkPackStatus.READY,
                )
        except IntegrityError:
            raced = await HomeworkPackRepository.get_by_key(
                db,
                weekly_log_id=weekly_log_id,
                student_id=student_id,
                day_index=day_index,
            )
            if raced is None:
                raise
            return raced

    @staticmethod
    async def _upsert_placeholder_pack(
        db: AsyncSession,
        *,
        existing: HomeworkPack | None,
        weekly_log_id: uuid.UUID,
        student_id: uuid.UUID,
        day_index: int,
        target_date: date,
        pack_type: HomeworkPackKind,
        band_snapshot: LearningBand,
        status: HomeworkPackStatus,
        error_message: str | None = None,
    ) -> HomeworkPack:
        if existing is not None:
            existing.status = status
            existing.error_message = error_message
            await db.flush()
            return existing

        try:
            async with db.begin_nested():
                return await HomeworkPackRepository.create_pack(
                    db,
                    student_id=student_id,
                    weekly_log_id=weekly_log_id,
                    pack_type=pack_type,
                    day_index=day_index,
                    target_date=target_date,
                    band_snapshot=band_snapshot,
                    pack_title="",
                    estimated_minutes=10,
                    exercises_json=[],
                    status=status,
                    error_message=error_message,
                )
        except IntegrityError:
            raced = await HomeworkPackRepository.get_by_key(
                db,
                weekly_log_id=weekly_log_id,
                student_id=student_id,
                day_index=day_index,
            )
            if raced is None:
                raise
            return raced

    @classmethod
    async def generate_initial_weekly_packs(
        cls,
        db: AsyncSession,
        weekly_log_id: uuid.UUID,
        *,
        day_indices: list[int] | None = None,
        ai_client: HomeworkAIClientProtocol | None = None,
        srs_items_by_student: dict[uuid.UUID, list[CurriculumItem]] | None = None,
    ) -> WeeklyPackBatchResult:
        """Idempotently issue weekly tokens and packs for Day 1 (or requested days).

        Reuses one AI call per ``(day_index, learning_band, srs_signature)`` when
        students have no differentiated SRS items (~60% AI cost reduction), and
        creates a personalized pack whenever student-specific SRS review items
        are provided.
        """
        result = WeeklyPackBatchResult(
            weekly_log_id=str(weekly_log_id),
            status="completed",
        )
        log = await WeeklyClassLogRepository.get_by_id_with_course_and_items(
            db, log_id=weekly_log_id
        )
        if log is None:
            result.status = "not_found"
            return result

        if log.status != WeeklyLogStatus.PUBLISHED:
            result.status = "skipped_not_published"
            return result

        course = log.course
        profile = course.curriculum_profile if course is not None else None
        if course is None or profile is None:
            result.status = "skipped_missing_profile"
            logger.warning(
                "Skipping homework pack generation: course has no curriculum_profile",
                extra={"weekly_log_id": str(weekly_log_id)},
            )
            return result

        all_log_items = [
            link.curriculum_item
            for link in log.log_items
            if link.curriculum_item is not None
        ]
        if not all_log_items:
            result.status = "skipped_empty_items"
            return result

        active_enrollments = await CourseHomeworkRepository.list_active_enrollments(
            db, course_id=course.id
        )
        result.students_total = len(active_enrollments)
        if not active_enrollments:
            return result

        target_days = (
            sorted({d for d in day_indices if 1 <= d <= 5})
            if day_indices is not None
            else [1]
        )
        if not target_days:
            target_days = [1]

        client: HomeworkAIClientProtocol = ai_client or HomeworkAIServiceClient()

        # Ensure WeeklyAccessToken once per active student
        for _enrollment, student in active_enrollments:
            _, raw_token = await cls.ensure_weekly_access_token(
                db,
                weekly_log_id=log.id,
                student_id=student.id,
                week_start_date=log.week_start_date,
            )
            if raw_token is not None:
                result.tokens_created += 1
                result.issued_tokens[str(student.id)] = raw_token
            else:
                result.tokens_reused += 1

        # Band-level output cache keyed by (day_index, band, sorted_srs_codes)
        band_cache: dict[tuple[int, str, tuple[str, ...]], HomeworkPackOutput] = {}

        for day_index in target_days:
            day_items = resolve_items_for_day(log, day_index)
            if not day_items:
                continue
            day_item_ids = [item.id for item in day_items]
            day_teacher_notes = resolve_teacher_notes_for_day(log, day_index)
            pack_kind = (
                HomeworkPackKind.FRIDAY_QUIZ
                if day_index == 5
                else HomeworkPackKind.DAILY
            )
            pack_type_literal: HomeworkPackType = (
                "friday_quiz" if day_index == 5 else "daily"
            )
            target_date = log.week_start_date + timedelta(days=day_index - 1)
            srs_reference_time = datetime.combine(
                target_date, time(23, 59, 59), tzinfo=UTC
            )

            for enrollment, student in active_enrollments:
                existing_pack = await HomeworkPackRepository.get_by_key(
                    db,
                    weekly_log_id=log.id,
                    student_id=student.id,
                    day_index=day_index,
                )
                if (
                    existing_pack is not None
                    and existing_pack.status in READY_OR_DONE_STATUSES
                ):
                    result.packs_skipped_existing += 1
                    continue

                if pack_type_literal == "friday_quiz":
                    student_srs: list[CurriculumItem] = []
                elif srs_items_by_student and student.id in srs_items_by_student:
                    student_srs = srs_items_by_student[student.id]
                else:
                    student_srs = await SRSSelectorService.get_review_items(
                        db,
                        student_id=student.id,
                        weekly_item_ids=day_item_ids,
                        limit=3,
                        reference_time=srs_reference_time,
                    )
                srs_signature = tuple(sorted({item.code for item in student_srs}))
                cache_key = (day_index, enrollment.learning_band.value, srs_signature)

                pack_output = band_cache.get(cache_key)
                if pack_output is not None:
                    result.ai_calls_reused += 1
                else:
                    gen_request = build_generation_request(
                        profile=profile,
                        weekly_items=day_items,
                        srs_review_items=student_srs,
                        difficulty_band=enrollment.learning_band,
                        pack_type=pack_type_literal,
                        teacher_notes=day_teacher_notes,
                    )
                    try:
                        pack_output = await client.generate_pack(gen_request)
                    except HomeworkAIServiceError as exc:
                        result.packs_failed += 1
                        await cls._upsert_placeholder_pack(
                            db,
                            existing=existing_pack,
                            weekly_log_id=log.id,
                            student_id=student.id,
                            day_index=day_index,
                            target_date=target_date,
                            pack_type=pack_kind,
                            band_snapshot=enrollment.learning_band,
                            status=HomeworkPackStatus.FAILED,
                            error_message=exc.message,
                        )
                        continue

                    band_cache[cache_key] = pack_output
                    result.ai_calls_made += 1
                    await cls._record_be14_usage(
                        db,
                        output=pack_output,
                        weekly_log_id=log.id,
                        band=enrollment.learning_band,
                        day_index=day_index,
                        pack_type=pack_type_literal,
                    )

                await cls._upsert_pack_from_output(
                    db,
                    existing=existing_pack,
                    weekly_log_id=log.id,
                    student_id=student.id,
                    day_index=day_index,
                    target_date=target_date,
                    pack_type=pack_kind,
                    band_snapshot=enrollment.learning_band,
                    output=pack_output,
                )
                result.packs_created += 1

        await db.commit()
        if result.packs_failed > 0 and result.packs_created == 0:
            result.status = "failed"
        elif result.packs_failed > 0:
            result.status = "partial"

        logger.info(
            "Processed initial weekly homework packs batch",
            extra=result.to_summary_dict(),
        )
        return result

    @classmethod
    async def ensure_day_pack_for_student(
        cls,
        db: AsyncSession,
        *,
        weekly_log: WeeklyClassLog,
        course: Course,
        student_id: uuid.UUID,
        learning_band: LearningBand,
        day_index: int,
        ai_client: HomeworkAIClientProtocol | None = None,
        enqueue_async_on_failure: bool = True,
    ) -> HomeworkPack | None:
        """Controlled fallback ensuring a student's pack exists for day_index (1..5).

        Returns existing ready/in-progress/completed pack immediately (0 AI tokens).
        Otherwise generates on demand or persists a safe ``pending`` placeholder and
        enqueues a Celery retry without breaking the student session.
        """
        clamped_day = max(1, min(day_index, 5))
        existing = await HomeworkPackRepository.get_by_key(
            db,
            weekly_log_id=weekly_log.id,
            student_id=student_id,
            day_index=clamped_day,
        )
        if existing is not None and existing.status in READY_OR_DONE_STATUSES:
            return existing

        profile = course.curriculum_profile
        if profile is None:
            return existing

        weekly_items = resolve_items_for_day(weekly_log, clamped_day)
        if not weekly_items:
            return existing
        day_teacher_notes = resolve_teacher_notes_for_day(weekly_log, clamped_day)

        pack_kind = (
            HomeworkPackKind.FRIDAY_QUIZ
            if clamped_day == 5
            else HomeworkPackKind.DAILY
        )
        pack_type_literal: HomeworkPackType = (
            "friday_quiz" if clamped_day == 5 else "daily"
        )
        target_date = weekly_log.week_start_date + timedelta(days=clamped_day - 1)

        # Avoid repeating prompts from earlier days in the same week
        prior_packs = await HomeworkPackRepository.list_for_student_week(
            db, weekly_log_id=weekly_log.id, student_id=student_id
        )
        previous_prompts: list[str] = []
        for prior in prior_packs:
            if prior.day_index == clamped_day:
                continue
            for ex in prior.exercises_json or []:
                prompt_val = ex.get("prompt")
                if isinstance(prompt_val, str) and prompt_val.strip():
                    previous_prompts.append(prompt_val.strip())

        weekly_item_ids = [item.id for item in weekly_items]
        srs_reference_time = datetime.combine(
            target_date, time(23, 59, 59), tzinfo=UTC
        )
        srs_items = (
            []
            if pack_type_literal == "friday_quiz"
            else await SRSSelectorService.get_review_items(
                db,
                student_id=student_id,
                weekly_item_ids=weekly_item_ids,
                limit=3,
                reference_time=srs_reference_time,
            )
        )
        gen_request = build_generation_request(
            profile=profile,
            weekly_items=weekly_items,
            srs_review_items=srs_items,
            difficulty_band=learning_band,
            pack_type=pack_type_literal,
            teacher_notes=day_teacher_notes,
            previous_prompts_to_avoid=previous_prompts[:30],
        )

        client: HomeworkAIClientProtocol = ai_client or HomeworkAIServiceClient()
        try:
            output = await client.generate_pack(gen_request)
        except HomeworkAIServiceError as exc:
            placeholder = await cls._upsert_placeholder_pack(
                db,
                existing=existing,
                weekly_log_id=weekly_log.id,
                student_id=student_id,
                day_index=clamped_day,
                target_date=target_date,
                pack_type=pack_kind,
                band_snapshot=learning_band,
                status=HomeworkPackStatus.PENDING,
                error_message=exc.message,
            )
            await db.commit()
            if enqueue_async_on_failure:
                dispatch_student_day_pack_task(
                    weekly_log_id=weekly_log.id,
                    student_id=student_id,
                    day_index=clamped_day,
                )
            return placeholder

        await cls._record_be14_usage(
            db,
            output=output,
            weekly_log_id=weekly_log.id,
            band=learning_band,
            day_index=clamped_day,
            pack_type=pack_type_literal,
        )
        pack = await cls._upsert_pack_from_output(
            db,
            existing=existing,
            weekly_log_id=weekly_log.id,
            student_id=student_id,
            day_index=clamped_day,
            target_date=target_date,
            pack_type=pack_kind,
            band_snapshot=learning_band,
            output=output,
        )
        await db.commit()
        return pack


def dispatch_student_day_pack_task(
    *,
    weekly_log_id: uuid.UUID,
    student_id: uuid.UUID,
    day_index: int,
) -> bool:
    """Safely enqueue Celery fallback task for a single student day pack."""
    from app.homework.tasks import generate_student_day_pack

    try:
        generate_student_day_pack.delay(
            str(weekly_log_id),
            str(student_id),
            day_index,
        )
        return True
    except Exception as exc:
        logger.warning(
            "Unable to enqueue generate_student_day_pack Celery task",
            extra={
                "weekly_log_id": str(weekly_log_id),
                "day_index": day_index,
                "error_type": type(exc).__name__,
            },
        )
        return False
