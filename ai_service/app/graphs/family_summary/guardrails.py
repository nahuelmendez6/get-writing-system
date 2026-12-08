"""Deterministic guardrails for family_summary_graph (HW-AI-03).

Validates:
- Strict Pydantic v2 FamilySummaryOutput contract.
- Mobile reading cap (<= 180 words total -> < 40 seconds on mobile).
- Warm, guilt-free Spanish tone (blocks shaming/punitive phrases).
- Zero learning_band leakage (support / core / plus / banda).
- Zero hard PII leakage (email / phone / ID / address).
- Strict factual fidelity (no fabricated quiz scores when friday_quiz_score is None,
  no false multi-day praise when days_practiced == 0).
"""

import re
from typing import Any, Final

from pydantic import ValidationError

from app.core.sanitizer import PIISanitizer
from app.schemas.homework import FamilySummaryOutput, FamilySummaryRequest

MAX_TOTAL_WORDS: Final[int] = 180

_SHAMING_PATTERNS: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(r"\b(vago|vaga|perezos[oa]|suspendid[oa]|suspenso|fracaso)\b", re.IGNORECASE),
    re.compile(r"\b(castigo|castigar|debería esforzarse más|muy mal)\b", re.IGNORECASE),
    re.compile(r"\b(retrasad[oa]|torpe|incapaz|no sirve)\b", re.IGNORECASE),
)

_BAND_LEAK_PATTERNS: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(r"\blearning_band\b", re.IGNORECASE),
    re.compile(r"\bbanda\s+(de\s+)?(support|core|plus|apoyo|refuerzo)\b", re.IGNORECASE),
    re.compile(r"\bnivel\s+(support|core|plus)\b", re.IGNORECASE),
    re.compile(r"\b(support|core|plus)\s+band\b", re.IGNORECASE),
    re.compile(r"\bgrupo\s+(bajo|alto|lento|rápido)\b", re.IGNORECASE),
)

_QUIZ_SCORE_MENTION_RE: Final[re.Pattern[str]] = re.compile(
    r"(\b\d{1,3}\s?%|\b\d{1,2}\s*/\s*10\b|sacó un \d|obtuvo un \d|nota del (mini-?)?quiz)",
    re.IGNORECASE,
)

_FALSE_ZERO_DAY_PRAISE_RE: Final[re.Pattern[str]] = re.compile(
    r"(practicado\s+[2-7]\s+días|todos los días|5\s*/\s*5|semana perfecta de práctica)",
    re.IGNORECASE,
)

_SPANISH_COMMON_MARKERS: Final[frozenset[str]] = frozenset(
    {
        "semana",
        "hemos",
        "con",
        "para",
        "que",
        "próxima",
        "casa",
        "minutos",
        "esta",
        "días",
        "día",
        "en",
        "la",
        "el",
        "los",
        "las",
    }
)


def validate_family_summary(
    *,
    draft_summary: dict[str, Any] | None,
    request: FamilySummaryRequest,
) -> tuple[FamilySummaryOutput | None, list[str]]:
    """Validate draft against schema, length (<40s), Spanish tone, privacy, and facts."""
    if not draft_summary:
        return None, ["Generated draft_summary is empty or missing."]

    try:
        output = FamilySummaryOutput.model_validate(draft_summary)
    except ValidationError as exc:
        return None, [
            f"Schema validation error at {'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        ]

    errors: list[str] = []
    blocks = {
        "what_we_worked_on": output.what_we_worked_on,
        "effort_and_consistency": output.effort_and_consistency,
        "strengths_and_next_steps": output.strengths_and_next_steps,
        "home_tip_2min": output.home_tip_2min,
    }
    full_text = " ".join(blocks.values())
    words = full_text.split()

    # 1. Mobile reading time cap (< 40 seconds ~ <= 180 words)
    if len(words) > MAX_TOTAL_WORDS:
        errors.append(
            f"Summary exceeds mobile reading cap ({len(words)} words > {MAX_TOTAL_WORDS})."
        )

    # 2. Spanish language sanity check
    lower_tokens = {
        re.sub(r"[^a-záéíóúñü]", "", tok.lower()) for tok in words if tok.strip()
    }
    if len(lower_tokens.intersection(_SPANISH_COMMON_MARKERS)) < 4:
        errors.append("Summary must be written clearly in Spanish (language='es').")

    # 3. Positive, guilt-free tone check
    for name, text in blocks.items():
        for pattern in _SHAMING_PATTERNS:
            if pattern.search(text):
                errors.append(
                    f"{name}: contains shaming or punitive wording not allowed for families."
                )
                break

    # 4. Zero learning_band leakage
    for name, text in blocks.items():
        for pattern in _BAND_LEAK_PATTERNS:
            if pattern.search(text):
                errors.append(
                    f"{name}: leaked internal learning_band / ability group label."
                )
                break

    # 5. Zero hard PII leakage (EMAIL, PHONE, ID, ADDRESS)
    for name, text in blocks.items():
        sanitized = PIISanitizer.sanitize(text, force=True)
        hard_pii = [
            r.category
            for r in sanitized.redactions
            if r.category in {"EMAIL", "PHONE", "ID", "ADDRESS"}
        ]
        if hard_pii:
            errors.append(
                f"{name}: contains sensitive PII categories {sorted(set(hard_pii))}."
            )

    # 6. Strict factual fidelity
    if request.friday_quiz_score is None and _QUIZ_SCORE_MENTION_RE.search(full_text):
        errors.append(
            "Factual mismatch: friday_quiz_score is None, so summary must not "
            "invent or mention a Mini-Quiz score or percentage."
        )

    if request.days_practiced == 0 and _FALSE_ZERO_DAY_PRAISE_RE.search(full_text):
        errors.append(
            "Factual mismatch: days_practiced is 0, so summary must not claim "
            "multi-day practice occurred."
        )

    if errors:
        return None, errors
    return output, []
