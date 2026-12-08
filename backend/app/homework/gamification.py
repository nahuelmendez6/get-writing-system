"""Effort-centered gamification engine (stars, school-day streaks, badges) (HW-BE-04).

Never penalizes students with lost lives. Rewards finishing exercises, persisting
after an error, completing daily packs, and maintaining consistency across
configurable school days without breaking streaks on weekends.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, timedelta

from app.core.config import settings
from app.homework.models import HomeworkPackKind, StudentGamificationStats

BADGE_FIRST_STEP = "Primer paso"
BADGE_THREE_DAY_STREAK = "3 días seguidos"
BADGE_FULL_WEEK = "Semana completa"
BADGE_NEVER_GIVE_UP = "Sin rendirse"
BADGE_FRIDAY_CHAMPION = "Campeón del viernes"

STARS_EXERCISE_CORRECT = 2
STARS_EXERCISE_EFFORT_COMPLETE = 1
STARS_DAILY_PACK_BONUS = 5
STARS_FRIDAY_QUIZ_BONUS = 10


def get_configured_school_weekdays(
    school_weekdays: Collection[int] | None = None,
) -> frozenset[int]:
    """Return valid ISO weekday indices (0=Mon..6=Sun) that count for streaks."""
    raw = (
        school_weekdays
        if school_weekdays is not None
        else settings.HOMEWORK_SCHOOL_WEEKDAYS
    )
    valid = frozenset(day for day in raw if 0 <= day <= 6)
    return valid or frozenset({0, 1, 2, 3, 4})


def count_missed_school_days(
    *,
    previous_date: date,
    current_date: date,
    school_weekdays: Collection[int] | None = None,
) -> int:
    """Count school days strictly between ``previous_date`` and ``current_date``.

    Weekends (Saturday=5, Sunday=6 by default) are excluded so practicing on
    Friday and resuming on Monday yields 0 missed school days and preserves the
    student's streak.
    """
    if current_date <= previous_date:
        return 0

    active_days = get_configured_school_weekdays(school_weekdays)
    missed = 0
    cursor = previous_date + timedelta(days=1)
    while cursor < current_date:
        if cursor.weekday() in active_days:
            missed += 1
        cursor += timedelta(days=1)
    return missed


@dataclass(frozen=True)
class GamificationUpdateResult:
    """Delta produced by a graded attempt and optional pack completion."""

    stars_earned: int
    newly_unlocked_badges: list[str]
    current_streak: int
    longest_streak: int
    total_stars: int
    badges: list[str]


class GamificationService:
    """Updates StudentGamificationStats for effort, streaks, and consistency badges."""

    @staticmethod
    def _unlock_badge(
        badges: list[str],
        newly_unlocked: list[str],
        badge_name: str,
    ) -> None:
        if badge_name not in badges:
            badges.append(badge_name)
            newly_unlocked.append(badge_name)

    @classmethod
    def update_streak_for_practice_date(
        cls,
        stats: StudentGamificationStats,
        *,
        practice_date: date,
        school_weekdays: Collection[int] | None = None,
    ) -> None:
        """Advance or reset streak on pack completion without penalizing weekends."""
        prev = stats.last_practice_date
        if prev is None:
            stats.current_streak = 1
            stats.last_practice_date = practice_date
        elif practice_date <= prev:
            # Already practiced today (or earlier historical pack); never break streak
            if stats.current_streak == 0:
                stats.current_streak = 1
        else:
            missed = count_missed_school_days(
                previous_date=prev,
                current_date=practice_date,
                school_weekdays=school_weekdays,
            )
            if missed == 0:
                stats.current_streak += 1
            else:
                stats.current_streak = 1
            stats.last_practice_date = practice_date

        if stats.current_streak > stats.longest_streak:
            stats.longest_streak = stats.current_streak

    @classmethod
    def apply_attempt_outcome(
        cls,
        stats: StudentGamificationStats,
        *,
        is_correct: bool,
        attempt_number: int,
        exercise_finalized: bool,
        pack_completed: bool,
        pack_type: HomeworkPackKind,
        practice_date: date,
        full_week_completed: bool = False,
        school_weekdays: Collection[int] | None = None,
    ) -> GamificationUpdateResult:
        """Compute stars, streak progression, and consistency badges in place."""
        stars_earned = 0
        badges = list(stats.badges_json or [])
        newly_unlocked: list[str] = []

        # Effort-centered stars for exercise completion (never subtract lives/stars)
        if exercise_finalized:
            if is_correct:
                stars_earned += STARS_EXERCISE_CORRECT
            else:
                stars_earned += STARS_EXERCISE_EFFORT_COMPLETE

        # Persistence badge: getting it right on Attempt 2 with the hint!
        if is_correct and attempt_number == 2:
            cls._unlock_badge(badges, newly_unlocked, BADGE_NEVER_GIVE_UP)

        # Completing a full daily or Friday quiz pack
        if pack_completed:
            stars_earned += (
                STARS_FRIDAY_QUIZ_BONUS
                if pack_type == HomeworkPackKind.FRIDAY_QUIZ
                else STARS_DAILY_PACK_BONUS
            )
            cls.update_streak_for_practice_date(
                stats,
                practice_date=practice_date,
                school_weekdays=school_weekdays,
            )
            cls._unlock_badge(badges, newly_unlocked, BADGE_FIRST_STEP)

            if stats.current_streak >= 3:
                cls._unlock_badge(badges, newly_unlocked, BADGE_THREE_DAY_STREAK)

            if pack_type == HomeworkPackKind.FRIDAY_QUIZ:
                cls._unlock_badge(badges, newly_unlocked, BADGE_FRIDAY_CHAMPION)

            if full_week_completed:
                cls._unlock_badge(badges, newly_unlocked, BADGE_FULL_WEEK)
        elif exercise_finalized:
            cls._unlock_badge(badges, newly_unlocked, BADGE_FIRST_STEP)

        stats.total_stars += stars_earned
        stats.badges_json = badges

        return GamificationUpdateResult(
            stars_earned=stars_earned,
            newly_unlocked_badges=newly_unlocked,
            current_streak=stats.current_streak,
            longest_streak=stats.longest_streak,
            total_stars=stats.total_stars,
            badges=list(badges),
        )
