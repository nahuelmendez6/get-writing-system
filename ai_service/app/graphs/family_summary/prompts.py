"""Versioned prompts for family_summary_graph (HW-AI-03)."""

import json
from typing import Final

from app.schemas.homework import FamilySummaryRequest

PROMPT_VERSION: Final[str] = "fam_sum_v1.0"


def build_family_summary_system_prompt() -> str:
    """Build the British English system prompt for warm, factual, mobile-short family reports."""
    return (
        "You are the Get Idiomas pedagogical team writing a weekly summary "
        "in British English for families of English learners.\n"
        "MANDATORY RULES:\n"
        "1. Respond EXCLUSIVELY in valid JSON with the exact keys:\n"
        '   "what_we_worked_on", "effort_and_consistency", '
        '"strengths_and_next_steps", "home_tip_2min".\n'
        "2. Language: warm, friendly, and clear British English (e.g. 'practised', "
        "'favourite', 'colour'), with NO technical linguistic jargon.\n"
        "3. Mobile-friendly reading in under 40 seconds: maximum 150 words in total "
        "across the 4 blocks (30-40 words per block).\n"
        "4. STRICT FACTUAL FIDELITY:\n"
        "   - Never invent topics, scores, or days practised.\n"
        "   - If friday_quiz_score is null, do NOT mention any Mini-Quiz score "
        "or percentage.\n"
        "   - If days_practiced is 0 or 1, use an empathetic, encouraging tone "
        "with NO guilt or blame.\n"
        "   - If days_practiced is 5, celebrate their consistency warmly.\n"
        "5. PRIVACY: Use only the student's first name provided. NEVER mention "
        "internal bands (support, core, plus), surnames, emails, or personal data.\n"
        "6. The home_tip_2min block must suggest a concrete 2-minute micro-activity "
        "that any parent or carer can do at home without needing advanced English."
    )


def build_family_summary_user_prompt(
    *,
    request: FamilySummaryRequest,
    sanitized_topics: list[str],
    sanitized_mastered: list[str],
    sanitized_review: list[str],
    sanitized_traps: list[str],
    retry_feedback: list[str] | None = None,
) -> str:
    """Build the anonymized factual payload prompt for the LLM."""
    payload = {
        "student_first_name": request.student_first_name,
        "level_name": request.level_name,
        "week_label": request.week_label,
        "days_practiced": request.days_practiced,
        "total_minutes": request.total_minutes,
        "current_streak": request.current_streak,
        "topics_covered": sanitized_topics,
        "friday_quiz_score": request.friday_quiz_score,
        "mastered_topics": sanitized_mastered,
        "review_topics": sanitized_review,
        "common_traps_hit": sanitized_traps,
        "language": request.language,
    }
    prompt = (
        f"Generate the weekly family summary ({PROMPT_VERSION}) in warm British English "
        "from these factual data points:\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2)}\n"
    )
    if retry_feedback:
        feedback_lines = "\n".join(f"- {err}" for err in retry_feedback)
        prompt += (
            "\nYOU MUST FIX the following validation issues detected in the "
            f"previous attempt:\n{feedback_lines}\n"
        )
    return prompt
