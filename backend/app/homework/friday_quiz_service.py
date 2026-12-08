"""Friday Mini-Quiz generation & structured mastery classification (HW-BE-05).

Classifies every tested curriculum item into:
- ``lo_que_dominas``: >= 80% accuracy across the week / Friday Mini-Quiz.
- ``lo_que_repasar``: < 80% accuracy across the week / Friday Mini-Quiz.
"""

import uuid
from collections import defaultdict

from sqlalchemy.ext.asyncio import AsyncSession

from app.homework.models import (
    HomeworkAttempt,
    HomeworkPack,
    HomeworkPackKind,
)
from app.homework.repositories import (
    CurriculumRepository,
    HomeworkAttemptRepository,
)
from app.homework.student_schemas import (
    FridayQuizResultSchema,
    FridayQuizTopicOutcomeSchema,
)

MASTERY_THRESHOLD_PCT: float = 80.0


class FridayQuizService:
    """Computes and persists structured Friday Mini-Quiz outcomes."""

    @staticmethod
    async def compute_and_persist_result(
        db: AsyncSession,
        *,
        student_id: uuid.UUID,
        friday_pack: HomeworkPack,
    ) -> FridayQuizResultSchema:
        """Calculate total Friday quiz score and lo_que_dominas / lo_que_repasar."""
        if friday_pack.pack_type != HomeworkPackKind.FRIDAY_QUIZ:
            raise ValueError("compute_and_persist_result requires a friday_quiz pack.")

        quiz_attempts = await HomeworkAttemptRepository.list_for_pack(
            db, pack_id=friday_pack.id
        )
        week_attempts = await HomeworkAttemptRepository.list_for_student_week(
            db,
            weekly_log_id=friday_pack.weekly_log_id,
            student_id=student_id,
        )

        # 1. Compute Friday Mini-Quiz total score (1 attempt per exercise)
        total_exercises = len(friday_pack.exercises_json or [])
        quiz_attempt_by_ex: dict[str, HomeworkAttempt] = {
            att.exercise_id: att for att in quiz_attempts
        }
        correct_count = sum(
            1 for att in quiz_attempt_by_ex.values() if att.is_correct
        )
        total_count = (
            total_exercises if total_exercises > 0 else len(quiz_attempt_by_ex)
        )
        total_score_pct = (
            round((correct_count / total_count) * 100.0, 1)
            if total_count > 0
            else 0.0
        )

        # 2. Aggregate week + Friday quiz accuracy per CurriculumItem
        code_by_exercise: dict[str, str] = {
            str(ex.get("exercise_id")): str(ex.get("curriculum_item_code"))
            for ex in (friday_pack.exercises_json or [])
            if ex.get("exercise_id") and ex.get("curriculum_item_code")
        }

        item_ids_in_attempts = list(
            {
                att.curriculum_item_id
                for att in week_attempts
                if att.curriculum_item_id is not None
            }
        )
        items_by_id = {
            item.id: item
            for item in await CurriculumRepository.get_items_by_ids(
                db, item_ids_in_attempts
            )
        }
        codes_in_pack = list(set(code_by_exercise.values()))
        items_by_code = {
            item.code: item
            for item in await CurriculumRepository.get_items_by_codes(db, codes_in_pack)
        }

        # Map each attempt to a canonical item code
        stats_by_code: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for att in week_attempts:
            item_code: str | None = None
            if (
                att.curriculum_item_id is not None
                and att.curriculum_item_id in items_by_id
            ):
                item_code = items_by_id[att.curriculum_item_id].code
            elif att.pack_id == friday_pack.id:
                item_code = code_by_exercise.get(att.exercise_id)

            if item_code is None:
                continue

            stats_by_code[item_code][1] += 1
            if att.is_correct:
                stats_by_code[item_code][0] += 1

        # Ensure any item present in the Friday quiz is represented
        for code in codes_in_pack:
            if code not in stats_by_code:
                stats_by_code[code] = [0, 0]

        lo_que_dominas: list[FridayQuizTopicOutcomeSchema] = []
        lo_que_repasar: list[FridayQuizTopicOutcomeSchema] = []

        for code, (correct_att, total_att) in stats_by_code.items():
            item_obj = items_by_code.get(code) or next(
                (i for i in items_by_id.values() if i.code == code),
                None,
            )
            accuracy_pct = (
                round((correct_att / total_att) * 100.0, 1) if total_att > 0 else 0.0
            )
            outcome = FridayQuizTopicOutcomeSchema(
                curriculum_item_id=item_obj.id if item_obj is not None else None,
                curriculum_item_code=code,
                title=item_obj.title if item_obj is not None else code,
                accuracy_pct=accuracy_pct,
                correct_attempts=correct_att,
                total_attempts=total_att,
            )
            if accuracy_pct >= MASTERY_THRESHOLD_PCT:
                lo_que_dominas.append(outcome)
            else:
                lo_que_repasar.append(outcome)

        lo_que_dominas.sort(
            key=lambda entry: (-entry.accuracy_pct, entry.curriculum_item_code)
        )
        lo_que_repasar.sort(
            key=lambda entry: (entry.accuracy_pct, entry.curriculum_item_code)
        )

        result = FridayQuizResultSchema(
            total_score_pct=total_score_pct,
            correct_count=correct_count,
            total_count=total_count,
            lo_que_dominas=lo_que_dominas,
            lo_que_repasar=lo_que_repasar,
        )
        friday_pack.quiz_result_json = result.model_dump(mode="json")
        await db.flush()
        return result
