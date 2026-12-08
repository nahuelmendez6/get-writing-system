"""Versioned prompts for family_summary_graph (HW-AI-03)."""

import json
from typing import Final

from app.schemas.homework import FamilySummaryRequest

PROMPT_VERSION: Final[str] = "fam_sum_v1.0"


def build_family_summary_system_prompt() -> str:
    """Build the Spanish system prompt for warm, factual, mobile-short family reports."""
    return (
        "Eres el equipo pedagógico de Get Idiomas escribiendo un resumen semanal "
        "en castellano para las familias de alumnos de inglés.\n"
        "REGLAS OBLIGATORIAS:\n"
        "1. Responde EXCLUSIVAMENTE en JSON válido con las claves exactas:\n"
        '   "what_we_worked_on", "effort_and_consistency", '
        '"strengths_and_next_steps", "home_tip_2min".\n'
        "2. Idioma: castellano cálido, cercano y claro, SIN jerga lingüística técnica.\n"
        "3. Lectura móvil en menos de 40 segundos: máximo 150 palabras en total "
        "entre los 4 bloques (30-40 palabras por bloque).\n"
        "4. FIDELIDAD ESTRICTA A LOS DATOS:\n"
        "   - No inventes temas, notas ni días practicados.\n"
        "   - Si friday_quiz_score es null, NO menciones ninguna nota ni porcentaje "
        "de Mini-Quiz.\n"
        "   - Si days_practiced es 0 o 1, usa un tono empático e invitador SIN culpa "
        "ni reproches.\n"
        "   - Si days_practiced es 5, celebra la constancia con entusiasmo.\n"
        "5. PRIVACIDAD: Usa solo el primer nombre recibido. NUNCA menciones bandas "
        "internas (support, core, plus), apellidos, emails ni datos personales.\n"
        "6. El bloque home_tip_2min debe proponer una micro-actividad concreta de "
        "2 minutos que cualquier padre o madre pueda hacer en casa aunque no hable "
        "inglés avanzado."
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
        f"Genera el resumen semanal para familias ({PROMPT_VERSION}) a partir de "
        "estos datos reales:\n"
        f"{json.dumps(payload, ensure_ascii=False, indent=2)}\n"
    )
    if retry_feedback:
        feedback_lines = "\n".join(f"- {err}" for err in retry_feedback)
        prompt += (
            "\nCORRIGE OBLIGATORIAMENTE los siguientes errores detectados en el "
            f"intento anterior:\n{feedback_lines}\n"
        )
    return prompt
