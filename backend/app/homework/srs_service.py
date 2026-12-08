"""Deterministic Leitner / simplified SM-2 Spaced Repetition Service (HW-BE-05).

Updates ``StudentConceptMastery`` deterministically on finalized exercise outcomes
(0 LLM calls) and selects due/recycled concepts via ``SRSSelectorService``.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.models import CurriculumItem, StudentConceptMastery
from app.homework.repositories import (
    CurriculumRepository,
    StudentConceptMasteryRepository,
)

LEITNER_INTERVALS: tuple[int, ...] = (1, 3, 7, 14, 30)
MASTERY_GAIN_FIRST_ATTEMPT: float = 12.0
MASTERY_DROP_FINAL_FAILURE: float = 18.0
SECOND_ATTEMPT_INTERVAL_DAYS: int = 2
FAILURE_REVIEW_INTERVAL_DAYS: int = 1


def compute_next_leitner_interval(consecutive_correct: int) -> int:
    """Map consecutive 1st-attempt successes to Leitner intervals (1->3->7->14->30)."""
    if consecutive_correct <= 1:
        return LEITNER_INTERVALS[0]
    idx = min(consecutive_correct - 1, len(LEITNER_INTERVALS) - 1)
    return LEITNER_INTERVALS[idx]


class SRSService:
    """Deterministic Leitner/SM-2 mastery updates for StudentConceptMastery."""

    @staticmethod
    def apply_finalized_outcome(
        mastery: StudentConceptMastery,
        *,
        is_correct: bool,
        attempt_number: int,
        practiced_at: datetime | None = None,
    ) -> StudentConceptMastery:
        """Apply Leitner/SM-2 update rules to a StudentConceptMastery row in place.

        Rules (HW-BE-05):
        - 1st-attempt correct: mastery_score increases, consecutive_correct += 1,
          interval_days advances along 1 -> 3 -> 7 -> 14 -> 30.
        - 2nd-attempt correct (with hint): neutral mastery_score, interval_days = 2.
        - Final failure: mastery_score decreases, consecutive_correct = 0,
          interval_days = 1 (reappears automatically in tomorrow's pack).
        """
        now = practiced_at or datetime.now(UTC)

        if is_correct and attempt_number == 1:
            mastery.total_attempts += 1
            mastery.consecutive_correct += 1
            mastery.mastery_score = round(
                min(100.0, mastery.mastery_score + MASTERY_GAIN_FIRST_ATTEMPT), 2
            )
            mastery.interval_days = compute_next_leitner_interval(
                mastery.consecutive_correct
            )
        elif is_correct and attempt_number == 2:
            # Attempt 1 missed + Attempt 2 solved with hint -> neutral maintenance
            mastery.total_attempts += 2
            mastery.total_errors += 1
            mastery.interval_days = SECOND_ATTEMPT_INTERVAL_DAYS
        else:
            # Final failure (Attempt 2 daily or Attempt 1 Friday quiz)
            attempts_spent = max(1, attempt_number)
            mastery.total_attempts += attempts_spent
            mastery.total_errors += attempts_spent
            mastery.consecutive_correct = 0
            mastery.mastery_score = round(
                max(0.0, mastery.mastery_score - MASTERY_DROP_FINAL_FAILURE), 2
            )
            mastery.interval_days = FAILURE_REVIEW_INTERVAL_DAYS

        mastery.last_practiced_at = now
        mastery.next_review_at = now + timedelta(days=mastery.interval_days)
        return mastery

    @classmethod
    async def record_finalized_exercise(
        cls,
        db: AsyncSession,
        *,
        student_id: uuid.UUID,
        curriculum_item_id: uuid.UUID,
        is_correct: bool,
        attempt_number: int,
        practiced_at: datetime | None = None,
    ) -> StudentConceptMastery:
        """Load or create StudentConceptMastery and persist the SRS update."""
        now = practiced_at or datetime.now(UTC)
        mastery = await StudentConceptMasteryRepository.get_or_create(
            db,
            student_id=student_id,
            curriculum_item_id=curriculum_item_id,
            default_next_review_at=now,
        )
        cls.apply_finalized_outcome(
            mastery,
            is_correct=is_correct,
            attempt_number=attempt_number,
            practiced_at=now,
        )
        await db.flush()
        return mastery


class SRSSelectorService:
    """Selects due spaced-repetition items plus recycled recall openers."""

    @staticmethod
    async def get_review_items(
        db: AsyncSession,
        student_id: uuid.UUID,
        weekly_item_ids: list[uuid.UUID],
        *,
        limit: int = 3,
        reference_time: datetime | None = None,
    ) -> list[CurriculumItem]:
        """Return up to ``limit`` review items prioritizing due weak SRS concepts.

        1. First picks overdue/due items (``next_review_at <= reference_time``)
           ordered by lowest ``mastery_score`` ASC, oldest ``next_review_at`` ASC.
        2. As fallback recall opener, appends at least 1 item from
           ``recycles_item_codes`` of ``weekly_item_ids`` when slots remain.
        """
        if limit <= 0:
            return []

        now = reference_time or datetime.now(UTC)
        due_rows = await StudentConceptMasteryRepository.list_due_for_student(
            db,
            student_id=student_id,
            reference_time=now,
            limit=limit,
        )

        selected: list[CurriculumItem] = []
        selected_codes: set[str] = set()
        for _mastery, item in due_rows:
            if item.code not in selected_codes:
                selected.append(item)
                selected_codes.add(item.code)

        if len(selected) >= limit or not weekly_item_ids:
            return selected[:limit]

        # Recall opener fallback from recycles_item_codes of this week's items
        weekly_items = await CurriculumRepository.get_items_by_ids(db, weekly_item_ids)
        weekly_codes = {item.code for item in weekly_items}

        candidate_codes: list[str] = []
        seen_candidates: set[str] = set()
        for item in weekly_items:
            for code in item.recycles_item_codes or []:
                if (
                    code not in selected_codes
                    and code not in weekly_codes
                    and code not in seen_candidates
                ):
                    seen_candidates.add(code)
                    candidate_codes.append(code)

        if not candidate_codes:
            return selected

        # Include at least 1 recall opener (or fill up to limit if no due SRS existed)
        fallback_slots = 1 if selected else min(limit, len(candidate_codes))
        fetched_recycled = await CurriculumRepository.get_items_by_codes(
            db, candidate_codes
        )
        by_code = {item.code: item for item in fetched_recycled}
        for code in candidate_codes:
            if len(selected) >= limit or fallback_slots <= 0:
                break
            recycled_item = by_code.get(code)
            if recycled_item is not None and recycled_item.code not in selected_codes:
                selected.append(recycled_item)
                selected_codes.add(recycled_item.code)
                fallback_slots -= 1

        return selected[:limit]
