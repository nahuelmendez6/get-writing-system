"""Unit tests for HW-BE-04 deterministic grader, normalization, and gamification."""

import time
import uuid
from datetime import date

import pytest

from app.core.exceptions import BadRequestError
from app.homework.exercise_schemas import ExerciseUnionAdapter
from app.homework.gamification import (
    BADGE_FIRST_STEP,
    BADGE_FRIDAY_CHAMPION,
    BADGE_FULL_WEEK,
    BADGE_NEVER_GIVE_UP,
    BADGE_THREE_DAY_STREAK,
    STARS_DAILY_PACK_BONUS,
    STARS_EXERCISE_CORRECT,
    STARS_EXERCISE_EFFORT_COMPLETE,
    STARS_FRIDAY_QUIZ_BONUS,
    GamificationService,
    count_missed_school_days,
)
from app.homework.grader import (
    ExerciseGraderService,
    normalize_english_answer,
)
from app.homework.models import HomeworkPackKind, StudentGamificationStats


@pytest.mark.parametrize(
    ("raw_a", "raw_b"),
    [
        ("don't have to", "do not have to"),
        ("You MUSTN'T run!", "you must not run."),
        ("It's got a long tail.", "it has got a long tail"),
        ("I've got three apples!", "I have got three apples"),
        ("I’d like some crisps, please?", "i would like some crisps please"),
        ("doesn't", "does not"),
        ("cannot", "can't"),
        ("There's   some   milk...", "there is some milk"),
    ],
)
def test_british_english_normalization_equivalences(raw_a: str, raw_b: str) -> None:
    """Normalization must match case, spaces, punctuation, and British contractions."""
    assert normalize_english_answer(raw_a) == normalize_english_answer(raw_b)


def test_grade_all_7_archetypes_two_attempts_and_latency() -> None:
    """Grade all 7 archetypes in pure Python (< 100 ms) verifying 2-attempt rules."""
    mc = ExerciseUnionAdapter.validate_python(
        {
            "exercise_id": "ex-1",
            "archetype": "multiple_choice",
            "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
            "difficulty_band": "core",
            "prompt": "Have we got ___ lemonade?",
            "hint": "Use 'any' in questions.",
            "positive_feedback": "Brilliant!",
            "options": ["some", "any", "a"],
            "correct_option_index": 1,
        }
    )
    dialogue = ExerciseUnionAdapter.validate_python(
        {
            "exercise_id": "ex-2",
            "archetype": "dialogue_response",
            "curriculum_item_code": "GET3-BM1-FUNC-SHOP",
            "difficulty_band": "core",
            "prompt": "Reply politely.",
            "hint": "Say please!",
            "positive_feedback": "Lovely manners!",
            "speaker_name": "Shopkeeper",
            "speaker_line": "Can I help you?",
            "options": ["Can I have some water, please?", "I like dogs."],
            "correct_option_index": 0,
        }
    )
    fill = ExerciseUnionAdapter.validate_python(
        {
            "exercise_id": "ex-3",
            "archetype": "fill_blank_bank",
            "curriculum_item_code": "GET3-U4-GRAM-MUSTNT",
            "difficulty_band": "plus",
            "prompt": "Complete the rule.",
            "hint": "Not allowed = mustn't.",
            "positive_feedback": "Spot on!",
            "sentence_template": "You ___ shout in class.",
            "word_bank": ["mustn't", "don't have to"],
            "accepted_answers": ["mustn't"],
            "allow_free_typing": True,
        }
    )
    unscramble = ExerciseUnionAdapter.validate_python(
        {
            "exercise_id": "ex-4",
            "archetype": "word_unscramble",
            "curriculum_item_code": "GET3-U1-GRAM-HAVE-GOT",
            "difficulty_band": "core",
            "prompt": "Order the sentence.",
            "hint": "Start with 'It's got'.",
            "positive_feedback": "Super sentence!",
            "scrambled_tokens": ["got", "It's", "wings.", "big"],
            "accepted_sentences": ["It's got big wings."],
        }
    )
    bucket = ExerciseUnionAdapter.validate_python(
        {
            "exercise_id": "ex-5",
            "archetype": "bucket_sort",
            "curriculum_item_code": "GET3-U4-GRAM-MUSTNT",
            "difficulty_band": "core",
            "prompt": "Sort into Not Allowed vs Not Necessary.",
            "hint": "Rules you cannot break go in A.",
            "positive_feedback": "Awesome sorting!",
            "bucket_a_label": "Not Allowed",
            "bucket_b_label": "Not Necessary",
            "items": [
                {"text": "Run in the corridor", "correct_bucket": "A"},
                {"text": "Wear a uniform on Sunday", "correct_bucket": "B"},
                {"text": "Hit a classmate", "correct_bucket": "A"},
            ],
        }
    )
    cloze = ExerciseUnionAdapter.validate_python(
        {
            "exercise_id": "ex-6",
            "archetype": "short_text_cloze",
            "curriculum_item_code": "GET3-BM4-READ-STORY",
            "difficulty_band": "core",
            "prompt": "Complete the story.",
            "hint": "Use 1 to 3 words in gap 2.",
            "positive_feedback": "Super reader!",
            "text": "Yesterday Ben [1] to the zoo and saw [2].",
            "gaps": [
                {
                    "gap_number": 1,
                    "options": ["went", "go", "going"],
                    "accepted_answers": ["went"],
                    "max_words": 1,
                },
                {
                    "gap_number": 2,
                    "options": None,
                    "accepted_answers": ["a small monkey", "small monkey"],
                    "max_words": 3,
                },
            ],
        }
    )
    phonics = ExerciseUnionAdapter.validate_python(
        {
            "exercise_id": "ex-7",
            "archetype": "phonics_sound_match",
            "curriculum_item_code": "GET1-PHON-SH",
            "difficulty_band": "support",
            "prompt": "Pick the 'sh' word.",
            "hint": "Listen to the start.",
            "positive_feedback": "Great ears!",
            "target_phoneme": "/ʃ/",
            "audio_asset_key": "phonics/sh.mp3",
            "options": ["shop", "cat"],
            "correct_option_index": 0,
        }
    )

    t0 = time.perf_counter()

    # 1. Multiple choice: wrong attempt 1 -> hint, allow_retry=True, NO answer
    mc_a1 = ExerciseGraderService.grade(
        exercise=mc,
        student_answer={"selected_option_index": 0},
        pack_type=HomeworkPackKind.DAILY,
        attempt_number=1,
    )
    assert mc_a1.is_correct is False
    assert mc_a1.allow_retry is True
    assert mc_a1.hint == "Use 'any' in questions."
    assert mc_a1.correct_answer is None

    # Multiple choice: wrong attempt 2 -> allow_retry=False, answer revealed
    mc_a2 = ExerciseGraderService.grade(
        exercise=mc,
        student_answer={"selected_option_index": 2},
        pack_type=HomeworkPackKind.DAILY,
        attempt_number=2,
    )
    assert mc_a2.is_correct is False
    assert mc_a2.allow_retry is False
    assert mc_a2.hint is None
    assert mc_a2.correct_answer == {
        "correct_option_index": 1,
        "correct_option_text": "any",
    }

    # 2. Dialogue response correct
    dlg_ok = ExerciseGraderService.grade(
        exercise=dialogue,
        student_answer={"selected_option_index": 0},
        pack_type=HomeworkPackKind.DAILY,
        attempt_number=1,
    )
    assert dlg_ok.is_correct is True
    assert dlg_ok.feedback_message == "Lovely manners!"

    # 3. FillBlankBank with British expanded contraction ("must not" == "mustn't")
    fill_ok = ExerciseGraderService.grade(
        exercise=fill,
        student_answer={"answer_text": "MUST NOT!"},
        pack_type=HomeworkPackKind.DAILY,
        attempt_number=1,
    )
    assert fill_ok.is_correct is True

    # 4. WordUnscramble via ordered_tokens AND expanded British contraction
    unscr_ok = ExerciseGraderService.grade(
        exercise=unscramble,
        student_answer={"ordered_tokens": ["It", "has", "got", "big", "wings"]},
        pack_type=HomeworkPackKind.DAILY,
        attempt_number=1,
    )
    assert unscr_ok.is_correct is True

    # 5. BucketSort partial failure on attempt 1 (hides expected_bucket)
    bucket_a1 = ExerciseGraderService.grade(
        exercise=bucket,
        student_answer={
            "assignments": {
                "Run in the corridor": "A",
                "Wear a uniform on Sunday": "A",  # wrong
                "Hit a classmate": "A",
            }
        },
        pack_type=HomeworkPackKind.DAILY,
        attempt_number=1,
    )
    assert bucket_a1.is_correct is False
    assert bucket_a1.allow_retry is True
    assert bucket_a1.item_results is not None
    assert [r.is_correct for r in bucket_a1.item_results] == [True, False, True]
    assert all(r.expected_bucket is None for r in bucket_a1.item_results)

    # BucketSort attempt 2 fail reveals expected_bucket
    bucket_a2 = ExerciseGraderService.grade(
        exercise=bucket,
        student_answer={
            "assignments": {
                "Run in the corridor": "A",
                "Wear a uniform on Sunday": "A",
                "Hit a classmate": "A",
            }
        },
        pack_type=HomeworkPackKind.DAILY,
        attempt_number=2,
    )
    assert bucket_a2.allow_retry is False
    assert bucket_a2.item_results is not None
    assert [r.expected_bucket for r in bucket_a2.item_results] == ["A", "B", "A"]

    # 6. ShortTextCloze: Movers Part 5 > 3 words rejected with exceeded_max_words
    cloze_too_long = ExerciseGraderService.grade(
        exercise=cloze,
        student_answer={"gap_answers": {"1": "went", "2": "a very big funny monkey"}},
        pack_type=HomeworkPackKind.DAILY,
        attempt_number=1,
    )
    assert cloze_too_long.is_correct is False
    assert cloze_too_long.gap_results is not None
    assert cloze_too_long.gap_results[0].is_correct is True
    assert cloze_too_long.gap_results[1].is_correct is False
    assert cloze_too_long.gap_results[1].exceeded_max_words is True
    assert cloze_too_long.gap_results[1].expected_answers is None

    # ShortTextCloze correct on attempt 2
    cloze_ok = ExerciseGraderService.grade(
        exercise=cloze,
        student_answer={"gap_answers": {"1": "went", "2": "A small monkey."}},
        pack_type=HomeworkPackKind.DAILY,
        attempt_number=2,
    )
    assert cloze_ok.is_correct is True

    # 7. PhonicsSoundMatch
    phonics_ok = ExerciseGraderService.grade(
        exercise=phonics,
        student_answer={"selected_option_index": 0},
        pack_type=HomeworkPackKind.PHONICS,
        attempt_number=1,
    )
    assert phonics_ok.is_correct is True

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 100.0, f"Grader took {elapsed_ms:.2f} ms (limit < 100 ms)"


def test_friday_quiz_single_attempt_no_hint_and_invalid_input_errors() -> None:
    """Friday Mini-Quiz enforces 1 attempt without hint and validates bad payloads."""
    mc = ExerciseUnionAdapter.validate_python(
        {
            "exercise_id": "ex-fri",
            "archetype": "multiple_choice",
            "curriculum_item_code": "GET3-U2-GRAM-SOME-ANY",
            "difficulty_band": "core",
            "prompt": "Pick one.",
            "hint": "Hidden Friday hint.",
            "positive_feedback": "Well done!",
            "options": ["some", "any"],
            "correct_option_index": 1,
        }
    )
    fri_fail = ExerciseGraderService.grade(
        exercise=mc,
        student_answer={"selected_option_index": 0},
        pack_type=HomeworkPackKind.FRIDAY_QUIZ,
        attempt_number=1,
    )
    assert fri_fail.is_correct is False
    assert fri_fail.allow_retry is False
    assert fri_fail.max_attempts == 1
    assert fri_fail.hint is None
    assert fri_fail.correct_answer == {
        "correct_option_index": 1,
        "correct_option_text": "any",
    }

    with pytest.raises(BadRequestError):
        ExerciseGraderService.grade(
            exercise=mc,
            student_answer={"selected_option_index": 0},
            pack_type=HomeworkPackKind.FRIDAY_QUIZ,
            attempt_number=2,
        )

    with pytest.raises(BadRequestError):
        ExerciseGraderService.grade(
            exercise=mc,
            student_answer={"selected_option_index": 99},
            pack_type=HomeworkPackKind.DAILY,
            attempt_number=1,
        )


def test_gamification_weekend_proof_streaks_stars_and_badges() -> None:
    """Streaks survive Fri->Mon weekends, reset on missed weekdays, unlock 5 badges."""
    # Fri 2026-10-09 -> Mon 2026-10-12: 0 missed school days
    assert (
        count_missed_school_days(
            previous_date=date(2026, 10, 9),
            current_date=date(2026, 10, 12),
        )
        == 0
    )
    # Mon 2026-10-12 -> Wed 2026-10-14: Tuesday missed (1)
    assert (
        count_missed_school_days(
            previous_date=date(2026, 10, 12),
            current_date=date(2026, 10, 14),
        )
        == 1
    )

    stats = StudentGamificationStats(
        student_id=uuid.uuid4(),
        current_streak=0,
        longest_streak=0,
        total_stars=0,
        badges_json=[],
        last_practice_date=None,
    )

    # Day 1 (Thursday 2026-10-08): 2nd-attempt win unlocks Sin rendirse + Primer paso
    r1 = GamificationService.apply_attempt_outcome(
        stats,
        is_correct=True,
        attempt_number=2,
        exercise_finalized=True,
        pack_completed=True,
        pack_type=HomeworkPackKind.DAILY,
        practice_date=date(2026, 10, 8),
    )
    assert r1.stars_earned == STARS_EXERCISE_CORRECT + STARS_DAILY_PACK_BONUS
    assert stats.current_streak == 1
    assert stats.longest_streak == 1
    assert BADGE_NEVER_GIVE_UP in stats.badges_json
    assert BADGE_FIRST_STEP in stats.badges_json

    # Day 2 (Fri 2026-10-09): Friday quiz fail still awards effort + quiz bonus
    r2 = GamificationService.apply_attempt_outcome(
        stats,
        is_correct=False,
        attempt_number=1,
        exercise_finalized=True,
        pack_completed=True,
        pack_type=HomeworkPackKind.FRIDAY_QUIZ,
        practice_date=date(2026, 10, 9),
        full_week_completed=True,
    )
    assert r2.stars_earned == STARS_EXERCISE_EFFORT_COMPLETE + STARS_FRIDAY_QUIZ_BONUS
    assert stats.current_streak == 2
    assert BADGE_FRIDAY_CHAMPION in stats.badges_json
    assert BADGE_FULL_WEEK in stats.badges_json

    # Day 3 (Monday 2026-10-12): weekend does NOT break streak -> reaches 3!
    r3 = GamificationService.apply_attempt_outcome(
        stats,
        is_correct=True,
        attempt_number=1,
        exercise_finalized=True,
        pack_completed=True,
        pack_type=HomeworkPackKind.DAILY,
        practice_date=date(2026, 10, 12),
    )
    assert stats.current_streak == 3
    assert stats.longest_streak == 3
    assert BADGE_THREE_DAY_STREAK in r3.newly_unlocked_badges

    # Missed Tuesday -> Wednesday resets current_streak to 1, preserves longest_streak=3
    GamificationService.apply_attempt_outcome(
        stats,
        is_correct=True,
        attempt_number=1,
        exercise_finalized=True,
        pack_completed=True,
        pack_type=HomeworkPackKind.DAILY,
        practice_date=date(2026, 10, 14),
    )
    assert stats.current_streak == 1
    assert stats.longest_streak == 3
