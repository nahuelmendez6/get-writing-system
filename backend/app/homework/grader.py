"""Pure-Python deterministic exercise grader for all 7 closed archetypes (HW-BE-04).

Zero LLM calls, < 100 ms per answer, enforcing:
- British English text normalization (case, whitespace, trailing punctuation,
  bidirectional contraction equivalence).
- Per-item evaluation for ``bucket_sort`` and per-gap evaluation for
  ``short_text_cloze`` (including Movers Part 5 1-3 word cap).
- 2-attempt rule with hint on daily/phonics packs; 1-attempt no-hint rule on
  ``friday_quiz`` packs.
"""

import re
from dataclasses import dataclass
from typing import Any

from app.core.exceptions import BadRequestError
from app.homework.exercise_schemas import (
    BucketKey,
    BucketSortExercise,
    DialogueResponseExercise,
    ExerciseUnion,
    FillBlankBankExercise,
    MultipleChoiceExercise,
    PhonicsSoundMatchExercise,
    ShortTextClozeExercise,
    WordUnscrambleExercise,
)
from app.homework.models import HomeworkPackKind

_APOSTROPHE_RE = re.compile(r"[’‘`´]")
_PUNCTUATION_RE = re.compile(r"[.,!?;:\"\(\)\[\]\{\}¡¿]")
_WHITESPACE_RE = re.compile(r"\s+")

# Multi-word & British English contractions ordered from most specific to general
_CONTRACTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # Specific "have got" forms BEFORE generic "'s -> is"
    (re.compile(r"\bit's got\b"), "it has got"),
    (re.compile(r"\bhe's got\b"), "he has got"),
    (re.compile(r"\bshe's got\b"), "she has got"),
    (re.compile(r"\bi've got\b"), "i have got"),
    (re.compile(r"\byou've got\b"), "you have got"),
    (re.compile(r"\bwe've got\b"), "we have got"),
    (re.compile(r"\bthey've got\b"), "they have got"),
    # Polite shop/dialogue "would like" forms
    (re.compile(r"\bi'd like\b"), "i would like"),
    (re.compile(r"\byou'd like\b"), "you would like"),
    (re.compile(r"\bhe'd like\b"), "he would like"),
    (re.compile(r"\bshe'd like\b"), "she would like"),
    (re.compile(r"\bwe'd like\b"), "we would like"),
    (re.compile(r"\bthey'd like\b"), "they would like"),
    # Negative contractions
    (re.compile(r"\bdon't\b"), "do not"),
    (re.compile(r"\bdoesn't\b"), "does not"),
    (re.compile(r"\bdidn't\b"), "did not"),
    (re.compile(r"\bmustn't\b"), "must not"),
    (re.compile(r"\bcan't\b"), "can not"),
    (re.compile(r"\bcannot\b"), "can not"),
    (re.compile(r"\bisn't\b"), "is not"),
    (re.compile(r"\baren't\b"), "are not"),
    (re.compile(r"\bwasn't\b"), "was not"),
    (re.compile(r"\bweren't\b"), "were not"),
    (re.compile(r"\bhaven't\b"), "have not"),
    (re.compile(r"\bhasn't\b"), "has not"),
    (re.compile(r"\bhadn't\b"), "had not"),
    (re.compile(r"\bwon't\b"), "will not"),
    (re.compile(r"\bwouldn't\b"), "would not"),
    (re.compile(r"\bshouldn't\b"), "should not"),
    (re.compile(r"\bcouldn't\b"), "could not"),
    # Positive be / have / will contractions
    (re.compile(r"\bi'm\b"), "i am"),
    (re.compile(r"\byou're\b"), "you are"),
    (re.compile(r"\bwe're\b"), "we are"),
    (re.compile(r"\bthey're\b"), "they are"),
    (re.compile(r"\bi've\b"), "i have"),
    (re.compile(r"\byou've\b"), "you have"),
    (re.compile(r"\bwe've\b"), "we have"),
    (re.compile(r"\bthey've\b"), "they have"),
    (re.compile(r"\bhe's\b"), "he is"),
    (re.compile(r"\bshe's\b"), "she is"),
    (re.compile(r"\bit's\b"), "it is"),
    (re.compile(r"\bthat's\b"), "that is"),
    (re.compile(r"\bthere's\b"), "there is"),
    (re.compile(r"\bwhat's\b"), "what is"),
    (re.compile(r"\bwhere's\b"), "where is"),
    (re.compile(r"\bwho's\b"), "who is"),
    (re.compile(r"\blet's\b"), "let us"),
    (re.compile(r"\bi'll\b"), "i will"),
    (re.compile(r"\byou'll\b"), "you will"),
    (re.compile(r"\bhe'll\b"), "he will"),
    (re.compile(r"\bshe'll\b"), "she will"),
    (re.compile(r"\bwe'll\b"), "we will"),
    (re.compile(r"\bthey'll\b"), "they will"),
)

RETRY_ENCOURAGEMENT = "Almost there! Have another try with this little clue."
RETRY_ENCOURAGEMENT_ES = "¡Casi lo tienes! Lee esta pista con calma y vuelve a intentarlo."
FINAL_FAIL_ENCOURAGEMENT = (
    "Good effort! Check the explanation below — you'll remember it next time!"
)
FINAL_FAIL_ENCOURAGEMENT_ES = (
    "¡Buen intento! Revisa la explicación del sistema para entender el porqué."
)
FRIDAY_FAIL_ENCOURAGEMENT = (
    "Nice try on the Friday Mini-Quiz! Check the right answer and keep going!"
)
FRIDAY_FAIL_ENCOURAGEMENT_ES = (
    "¡Buen esfuerzo en el Mini-Quiz del viernes! Revisa la respuesta correcta."
)
SYSTEM_EXPLANATION_PREFIX_ES = (
    "Mensaje del sistema: observa la regla antes de continuar para fijar lo aprendido."
)
SYSTEM_EXPLANATION_PREFIX_EN = (
    "System guide: read why this is the right answer before moving on."
)


def normalize_english_answer(raw_text: str) -> str:
    """Normalize student English text for deterministic British-English comparison."""
    text = raw_text.strip().lower()
    text = _APOSTROPHE_RE.sub("'", text)
    text = _PUNCTUATION_RE.sub(" ", text)
    text = _WHITESPACE_RE.sub(" ", text).strip()

    for pattern, replacement in _CONTRACTION_PATTERNS:
        text = pattern.sub(replacement, text)

    return _WHITESPACE_RE.sub(" ", text).strip()


def count_answer_words(raw_text: str) -> int:
    """Count words in an open cloze answer (Movers Part 5: 1-3 words)."""
    cleaned = _PUNCTUATION_RE.sub(" ", raw_text.strip())
    return len([tok for tok in cleaned.split() if tok])


@dataclass(frozen=True)
class BucketSortItemGrade:
    """Item-level grading breakdown for BucketSortExercise."""

    text: str
    selected_bucket: BucketKey | None
    is_correct: bool
    expected_bucket: BucketKey | None = None


@dataclass(frozen=True)
class ClozeGapGrade:
    """Gap-level grading breakdown for ShortTextClozeExercise."""

    gap_number: int
    submitted_answer: str
    is_correct: bool
    exceeded_max_words: bool = False
    expected_answers: list[str] | None = None


@dataclass(frozen=True)
class ExerciseGradeOutcome:
    """Deterministic grading output before gamification & persistence."""

    is_correct: bool
    allow_retry: bool
    attempt_number: int
    max_attempts: int
    hint: str | None
    feedback_message: str
    correct_answer: dict[str, Any] | None
    explanation: str | None = None
    system_message: str | None = None
    item_results: list[BucketSortItemGrade] | None = None
    gap_results: list[ClozeGapGrade] | None = None


class ExerciseGraderService:
    """Pure-Python deterministic evaluator for all 7 closed homework archetypes."""

    @staticmethod
    def max_attempts_for_pack(pack_type: HomeworkPackKind) -> int:
        """Return 1 for Friday Mini-Quiz and 2 for daily/phonics practice packs."""
        if pack_type == HomeworkPackKind.FRIDAY_QUIZ:
            return 1
        return 2

    @staticmethod
    def _build_correct_answer_payload(exercise: ExerciseUnion) -> dict[str, Any]:
        if isinstance(
            exercise,
            (
                MultipleChoiceExercise,
                DialogueResponseExercise,
                PhonicsSoundMatchExercise,
            ),
        ):
            idx = exercise.correct_option_index
            return {
                "correct_option_index": idx,
                "correct_option_text": exercise.options[idx],
            }
        if isinstance(exercise, FillBlankBankExercise):
            return {"accepted_answers": list(exercise.accepted_answers)}
        if isinstance(exercise, WordUnscrambleExercise):
            return {"accepted_sentences": list(exercise.accepted_sentences)}
        if isinstance(exercise, BucketSortExercise):
            return {
                "buckets": {
                    item.text: item.correct_bucket for item in exercise.items
                }
            }
        if isinstance(exercise, ShortTextClozeExercise):
            return {
                "gaps": {
                    str(gap.gap_number): list(gap.accepted_answers)
                    for gap in exercise.gaps
                }
            }
        raise ValueError(f"Unsupported exercise type: {type(exercise).__name__}")

    @classmethod
    def _evaluate_raw(
        cls,
        exercise: ExerciseUnion,
        student_answer: dict[str, Any],
        *,
        reveal_details: bool,
    ) -> tuple[
        bool,
        list[BucketSortItemGrade] | None,
        list[ClozeGapGrade] | None,
    ]:
        if isinstance(
            exercise,
            (
                MultipleChoiceExercise,
                DialogueResponseExercise,
                PhonicsSoundMatchExercise,
            ),
        ):
            selected = student_answer.get("selected_option_index")
            if not isinstance(selected, int) or isinstance(selected, bool):
                raise BadRequestError(
                    message=(
                        "Se requiere 'selected_option_index' (entero) para este "
                        "arquetipo."
                    ),
                    error_code="INVALID_ANSWER_FORMAT",
                )
            if selected < 0 or selected >= len(exercise.options):
                raise BadRequestError(
                    message="El índice de opción seleccionado está fuera de rango.",
                    error_code="INVALID_ANSWER_FORMAT",
                )
            return selected == exercise.correct_option_index, None, None

        if isinstance(exercise, FillBlankBankExercise):
            answer_text = student_answer.get("answer_text")
            if not isinstance(answer_text, str) or not answer_text.strip():
                raise BadRequestError(
                    message="Se requiere 'answer_text' no vacío para este ejercicio.",
                    error_code="INVALID_ANSWER_FORMAT",
                )
            norm_submitted = normalize_english_answer(answer_text)
            accepted_norm = {
                normalize_english_answer(ans) for ans in exercise.accepted_answers
            }
            return norm_submitted in accepted_norm, None, None

        if isinstance(exercise, WordUnscrambleExercise):
            ordered_tokens = student_answer.get("ordered_tokens")
            answer_text = student_answer.get("answer_text")
            if isinstance(ordered_tokens, list) and ordered_tokens:
                if not all(isinstance(tok, str) for tok in ordered_tokens):
                    raise BadRequestError(
                        message=(
                            "Todos los elementos de 'ordered_tokens' deben ser texto."
                        ),
                        error_code="INVALID_ANSWER_FORMAT",
                    )
                combined = " ".join(
                    tok.strip() for tok in ordered_tokens if tok.strip()
                )
            elif isinstance(answer_text, str) and answer_text.strip():
                combined = answer_text
            else:
                raise BadRequestError(
                    message=(
                        "Se requiere 'ordered_tokens' o 'answer_text' para ordenar "
                        "la frase."
                    ),
                    error_code="INVALID_ANSWER_FORMAT",
                )
            norm_submitted = normalize_english_answer(combined)
            accepted_norm = {
                normalize_english_answer(sent) for sent in exercise.accepted_sentences
            }
            return norm_submitted in accepted_norm, None, None

        if isinstance(exercise, BucketSortExercise):
            raw_assignments = student_answer.get("assignments")
            if not isinstance(raw_assignments, dict) or not raw_assignments:
                raise BadRequestError(
                    message=(
                        "Se requiere 'assignments' con la clasificación por tarjeta."
                    ),
                    error_code="INVALID_ANSWER_FORMAT",
                )
            normalized_assignments: dict[str, BucketKey] = {}
            for raw_text, raw_bucket in raw_assignments.items():
                if not isinstance(raw_text, str) or raw_bucket not in ("A", "B"):
                    raise BadRequestError(
                        message=(
                            "Cada asignación de 'bucket_sort' debe mapear texto a "
                            "'A' o 'B'."
                        ),
                        error_code="INVALID_ANSWER_FORMAT",
                    )
                key = _WHITESPACE_RE.sub(" ", raw_text.strip().lower())
                bucket_val: BucketKey = "A" if raw_bucket == "A" else "B"
                normalized_assignments[key] = bucket_val

            item_results: list[BucketSortItemGrade] = []
            for item in exercise.items:
                item_key = _WHITESPACE_RE.sub(" ", item.text.strip().lower())
                selected_bucket = normalized_assignments.get(item_key)
                item_ok = selected_bucket == item.correct_bucket
                item_results.append(
                    BucketSortItemGrade(
                        text=item.text,
                        selected_bucket=selected_bucket,
                        is_correct=item_ok,
                        expected_bucket=(
                            item.correct_bucket if reveal_details else None
                        ),
                    )
                )
            all_ok = all(res.is_correct for res in item_results)
            return all_ok, item_results, None

        if isinstance(exercise, ShortTextClozeExercise):
            raw_gaps = student_answer.get("gap_answers")
            if not isinstance(raw_gaps, dict) or not raw_gaps:
                raise BadRequestError(
                    message="Se requiere 'gap_answers' con las respuestas por hueco.",
                    error_code="INVALID_ANSWER_FORMAT",
                )
            parsed_gaps: dict[int, str] = {}
            for raw_num, raw_val in raw_gaps.items():
                try:
                    gap_num = int(raw_num)
                except (TypeError, ValueError) as exc:
                    raise BadRequestError(
                        message="Los identificadores de hueco deben ser enteros.",
                        error_code="INVALID_ANSWER_FORMAT",
                    ) from exc
                if not isinstance(raw_val, str):
                    raise BadRequestError(
                        message="Cada respuesta de hueco debe ser texto.",
                        error_code="INVALID_ANSWER_FORMAT",
                    )
                parsed_gaps[gap_num] = raw_val.strip()

            gap_results: list[ClozeGapGrade] = []
            for gap in exercise.gaps:
                submitted = parsed_gaps.get(gap.gap_number, "")
                exceeded = False
                if not submitted:
                    gap_ok = False
                elif gap.options is None:
                    # Movers Part 5 open gap: strictly enforce 1..max_words (1-3)
                    word_count = count_answer_words(submitted)
                    if word_count < 1 or word_count > gap.max_words:
                        exceeded = word_count > gap.max_words
                        gap_ok = False
                    else:
                        norm_sub = normalize_english_answer(submitted)
                        accepted_set = {
                            normalize_english_answer(a) for a in gap.accepted_answers
                        }
                        gap_ok = norm_sub in accepted_set
                else:
                    norm_sub = normalize_english_answer(submitted)
                    accepted_set = {
                        normalize_english_answer(a) for a in gap.accepted_answers
                    }
                    gap_ok = norm_sub in accepted_set

                gap_results.append(
                    ClozeGapGrade(
                        gap_number=gap.gap_number,
                        submitted_answer=submitted,
                        is_correct=gap_ok,
                        exceeded_max_words=exceeded,
                        expected_answers=(
                            list(gap.accepted_answers) if reveal_details else None
                        ),
                    )
                )
            all_ok = all(res.is_correct for res in gap_results)
            return all_ok, None, gap_results

        raise ValueError(f"Unsupported exercise type: {type(exercise).__name__}")

    @classmethod
    def grade(
        cls,
        *,
        exercise: ExerciseUnion,
        student_answer: dict[str, Any],
        pack_type: HomeworkPackKind,
        attempt_number: int,
        hint_language: str = "en",
    ) -> ExerciseGradeOutcome:
        """Grade an attempt applying 2-attempt active + Step 3 system explanation rules."""
        max_attempts = cls.max_attempts_for_pack(pack_type)
        if attempt_number < 1 or attempt_number > max_attempts:
            raise BadRequestError(
                message=(
                    f"Número de intento inválido ({attempt_number}) para máximo "
                    f"{max_attempts}."
                ),
                error_code="INVALID_ATTEMPT_NUMBER",
            )

        use_spanish = hint_language in ("es", "bilingual")
        is_final_attempt = attempt_number >= max_attempts
        is_correct, item_results, gap_results = cls._evaluate_raw(
            exercise,
            student_answer,
            reveal_details=is_final_attempt,
        )

        if is_correct:
            return ExerciseGradeOutcome(
                is_correct=True,
                allow_retry=False,
                attempt_number=attempt_number,
                max_attempts=max_attempts,
                hint=None,
                explanation=exercise.explanation,
                system_message=None,
                feedback_message=exercise.positive_feedback,
                correct_answer=None,
                item_results=item_results,
                gap_results=gap_results,
            )

        if not is_final_attempt:
            # Attempt 1 failed -> allow retry + pedagogical hint, NO solution yet
            return ExerciseGradeOutcome(
                is_correct=False,
                allow_retry=True,
                attempt_number=attempt_number,
                max_attempts=max_attempts,
                hint=exercise.hint,
                explanation=None,
                system_message=None,
                feedback_message=(
                    RETRY_ENCOURAGEMENT_ES if use_spanish else RETRY_ENCOURAGEMENT
                ),
                correct_answer=None,
                item_results=item_results,
                gap_results=gap_results,
            )

        # Step 3: Final attempt failed -> reveal solution + system pedagogical explanation
        if pack_type == HomeworkPackKind.FRIDAY_QUIZ:
            encouragement = (
                FRIDAY_FAIL_ENCOURAGEMENT_ES
                if use_spanish
                else FRIDAY_FAIL_ENCOURAGEMENT
            )
        else:
            encouragement = (
                FINAL_FAIL_ENCOURAGEMENT_ES
                if use_spanish
                else FINAL_FAIL_ENCOURAGEMENT
            )

        resolved_explanation = (exercise.explanation or "").strip() or exercise.hint
        system_msg = (
            SYSTEM_EXPLANATION_PREFIX_ES if use_spanish else SYSTEM_EXPLANATION_PREFIX_EN
        )

        return ExerciseGradeOutcome(
            is_correct=False,
            allow_retry=False,
            attempt_number=attempt_number,
            max_attempts=max_attempts,
            hint=None,
            explanation=resolved_explanation,
            system_message=system_msg,
            feedback_message=encouragement,
            correct_answer=cls._build_correct_answer_payload(exercise),
            item_results=item_results,
            gap_results=gap_results,
        )
