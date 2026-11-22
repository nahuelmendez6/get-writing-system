from typing import Any

from app.core.config import settings
from app.core.llm_client import get_llm_client
from app.core.logging import logger
from app.graph.prompts.templates import FEEDBACK_GENERATION_PROMPT
from app.graph.state import EvaluationState


def generate_feedback_deterministic(
    level: str,
    text_type: str,
    rubric_eval: dict[str, Any],
    mistakes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generates structured pedagogical feedback in Spanish based on rubric and mistake results."""
    institutional_score = rubric_eval.get("institutional_score", 7.0)
    length_penalty = rubric_eval.get("length_penalty", False)
    word_count_status = rubric_eval.get("word_count_status", "NORMAL")

    # 1. Overall feedback synthesis
    if institutional_score >= 8.0:
        overall_feedback = (
            f"Excelente desempeño general para el nivel {level}. Tu redacción demuestra "
            f"un dominio sólido del formato {text_type}, cumpliendo de forma eficaz "
            "con los objetivos comunicativos y manteniendo un registro apropiado."
        )
    elif institutional_score >= 6.0:
        overall_feedback = (
            f"Buen desempeño acorde a las expectativas del nivel {level}. El texto "
            f"comunica las ideas centrales del {text_type} con claridad, aunque "
            "se beneficiará de mayor precisión léxica y variedad en las estructuras complejas."
        )
    else:
        overall_feedback = (
            f"La redacción se encuentra por debajo del umbral de suficiencia para el nivel {level}. "
            "Es necesario reforzar el control gramatical, la coherencia entre párrafos y "
            "el cumplimiento exhaustivo de las instrucciones de la consigna."
        )

    # 2. Strengths (2 to 4 items)
    strengths: list[str] = [
        f"Adecuación al registro y convenciones formales del formato {text_type}.",
        "Desarrollo coherente de los argumentos principales orientados al lector meta.",
    ]
    if len(mistakes) <= 3:
        strengths.append("Buen control general de la ortografía y puntuación.")
    if not length_penalty:
        strengths.append(
            "Excelente gestión de la extensión ajustada a los límites requeridos."
        )

    # Ensure between 2 and 4 items
    strengths = strengths[:4]

    # 3. Areas for improvement (2 to 4 items)
    areas_for_improvement: list[str] = []
    if length_penalty:
        if word_count_status == "TOO_SHORT":
            areas_for_improvement.append(
                "Extensión insuficiente: Desarrollar con mayor profundidad cada punto de la consigna."
            )
        else:
            areas_for_improvement.append(
                "Exceso de palabras: Sintetizar las ideas para evitar redundancias y ajustarse al límite."
            )

    if mistakes:
        categories = {m.get("category", "grammar") for m in mistakes}
        if "grammar" in categories:
            areas_for_improvement.append(
                "Precisión gramatical: Revisar la concordancia sujeto-verbo y el uso de tiempos verbales."
            )
        if "vocabulary" in categories:
            areas_for_improvement.append(
                "Rango léxico: Evitar repeticiones incorporando colocaciones y sinónimos más avanzados."
            )
        if "spelling" in categories and len(areas_for_improvement) < 4:
            areas_for_improvement.append(
                "Ortografía: Prestar atención a palabras de grafía dudosa y falsos amigos comunes."
            )

    if len(areas_for_improvement) < 2:
        areas_for_improvement.append(
            "Uso de conectores: Incorporar una gama más variada de conectores discursivos (e.g. Furthermore, However)."
        )
    if len(areas_for_improvement) < 2:
        areas_for_improvement.append(
            "Párrafos balanceados: Asegurar que cada párrafo desarrolle una única idea central con su justificación."
        )

    areas_for_improvement = areas_for_improvement[:4]

    # 4. Actionable tips (exactly 3 items)
    actionable_tips: list[str] = [
        (
            "Planifica tu escritura en 3 fases: 5 minutos de lluvia de ideas y estructura, "
            "tiempo de redacción enfocado, y 5 minutos finales para auto-corregir."
        ),
        (
            f"Practica la incorporación de al menos 3 estructuras avanzadas de nivel {level} "
            "(como condicionales mixtos, inversiones o cláusulas relativas explicativas)."
        ),
        (
            "Crea un glosario personal con los errores recurrentes detectados en este feedback "
            "para repasarlo antes de redactar tu próxima entrega."
        ),
    ]

    return {
        "overall_feedback": overall_feedback,
        "strengths": strengths,
        "areas_for_improvement": areas_for_improvement,
        "actionable_tips": actionable_tips,
    }


async def feedback_gen_node(state: EvaluationState) -> dict[str, Any]:
    """Generates structured pedagogical feedback in Spanish tailored to the student."""
    text = state.get("sanitized_text", state.get("student_text", ""))
    level = state.get("level", "B2")
    text_type = state.get("text_type", "essay")
    rubric_eval = state.get("rubric_evaluation", {})
    mistakes = state.get("mistakes", [])

    logger.info(
        "Running feedback_gen_node for submission %s (level=%s, type=%s, provider=%s)",
        state.get("submission_id"),
        level,
        text_type,
        settings.LLM_PROVIDER,
    )

    if settings.LLM_PROVIDER == "mock" or not text.strip():
        feedback_data = generate_feedback_deterministic(
            level=level,
            text_type=text_type,
            rubric_eval=rubric_eval,
            mistakes=mistakes,
        )
        return {"feedback": feedback_data}

    try:
        # Extract criterion scores for prompt
        criteria_scores = {c.get("name"): c.get("score", 3.0) for c in rubric_eval.get("criteria", [])}
        institutional_score = rubric_eval.get("institutional_score", 7.0)

        prompt = FEEDBACK_GENERATION_PROMPT.format(
            level=level,
            text_type=text_type,
            institutional_score=institutional_score,
            student_text=text,
            content_score=criteria_scores.get("Content", 3.0),
            ca_score=criteria_scores.get("Communicative Achievement", 3.0),
            org_score=criteria_scores.get("Organisation", 3.0),
            lang_score=criteria_scores.get("Language", 3.0),
        )

        client = get_llm_client()
        data = await client.generate_json(prompt, temperature=0.3)

        overall = str(data.get("overall_feedback", "")).strip()
        raw_strengths = data.get("strengths", [])
        raw_areas = data.get("areas_for_improvement", [])
        raw_tips = data.get("actionable_tips", [])

        # Validate requirements for pedagogical feedback
        if overall and len(raw_strengths) >= 2 and len(raw_areas) >= 2:
            tips = [str(t) for t in raw_tips]
            if len(tips) < 3:
                det = generate_feedback_deterministic(level, text_type, rubric_eval, mistakes)
                for dt in det["actionable_tips"]:
                    if len(tips) < 3 and dt not in tips:
                        tips.append(dt)
            return {
                "feedback": {
                    "overall_feedback": overall,
                    "strengths": [str(s) for s in raw_strengths[:4]],
                    "areas_for_improvement": [str(a) for a in raw_areas[:4]],
                    "actionable_tips": [str(t) for t in tips[:3]],
                }
            }

        # Fallback if structure was slightly off
        feedback_data = generate_feedback_deterministic(
            level=level,
            text_type=text_type,
            rubric_eval=rubric_eval,
            mistakes=mistakes,
        )
        return {"feedback": feedback_data}

    except Exception as exc:
        logger.error(
            "LLM feedback generation failed for %s: %s. Using deterministic fallback.",
            state.get("submission_id"),
            exc,
        )
        feedback_data = generate_feedback_deterministic(
            level=level,
            text_type=text_type,
            rubric_eval=rubric_eval,
            mistakes=mistakes,
        )
        return {"feedback": feedback_data}
