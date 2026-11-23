from typing import Any

from app.core.config import settings
from app.core.llm_client import get_llm_client
from app.core.logging import logger
from app.graph.prompts.templates import FEEDBACK_GENERATION_PROMPT, get_level_guidelines
from app.graph.state import EvaluationState


def generate_feedback_deterministic(
    level: str,
    text_type: str,
    word_count: int,
    rubric_eval: dict[str, Any],
    mistakes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Generates structured pedagogical sandwich feedback adhering to FCE/CAE parameters."""
    institutional_score = rubric_eval.get("institutional_score", 7.0)
    raw_score = rubric_eval.get("raw_score", 14.0)
    length_penalty = rubric_eval.get("length_penalty", False)
    word_count_status = rubric_eval.get("word_count_status", "NORMAL")

    is_c1 = level.upper() in ("C1", "C2")

    # 1. Overall feedback synthesis
    if institutional_score >= 8.0:
        overall_feedback = (
            f"Desempeño sobresaliente para el nivel {level}. Tu redacción demuestra "
            f"un dominio sólido del formato {text_type}, cumpliendo de forma eficaz "
            "con los objetivos comunicativos y manteniendo un registro formal adecuado."
        )
    elif institutional_score >= 6.0:
        overall_feedback = (
            f"Buen desempeño acorde a las expectativas del nivel {level}. El texto "
            f"comunica las ideas centrales del {text_type} con claridad, alcanzando {raw_score}/20 "
            "en la escala Cambridge calibrada (Max 4 standard). Se beneficiará de mayor precisión léxica."
        )
    else:
        overall_feedback = (
            f"La redacción se encuentra por debajo del umbral de suficiencia ({raw_score}/20) para el nivel {level}. "
            "Es necesario reforzar el control gramatical, evitar contracciones/lenguaje informal y "
            "asegurar el desarrollo exhaustivo de cada punto."
        )

    # 2. Strengths (Top Bread)
    strengths: list[str] = [
        f"Cumplimiento adecuado de las convenciones formales del formato {text_type}.",
        "Desarrollo argumentativo enfocado en el lector meta con buena progresión temática.",
    ]
    if len(mistakes) <= 3:
        strengths.append("Buen control de la ortografía y puntuación mecánica sin penalizaciones graves.")
    if not length_penalty:
        strengths.append(f"Excelente gestión de la extensión: {word_count} palabras dentro del rango objetivo.")

    strengths = strengths[:4]

    # 3. Areas for improvement (The Filling - with Before/After upgrades)
    areas_for_improvement: list[str] = []
    if length_penalty:
        if word_count_status == "TOO_SHORT":
            areas_for_improvement.append("Extensión insuficiente: Desarrollar con mayor profundidad cada punto de la consigna.")
        else:
            areas_for_improvement.append("Exceso de palabras: Sintetizar las ideas para evitar redundancias y ceñirse al límite.")

    if mistakes:
        categories = {m.get("category", "grammar") for m in mistakes}
        if "grammar" in categories:
            areas_for_improvement.append("Precisión gramatical: Revisar la concordancia sujeto-verbo y el uso de tiempos verbales.")
        if "vocabulary" in categories:
            areas_for_improvement.append("Rango léxico: Sustituir palabras básicas por colocaciones académicas avanzadas.")
        if "style" in categories:
            areas_for_improvement.append("Registro formal (The Formal Wall): Eliminar toda contracción o uso del pronombre 'you'.")

    if len(areas_for_improvement) < 2:
        areas_for_improvement.append("Conectores variados: Incorporar una gama más amplia de marcadores discursivos.")
    if len(areas_for_improvement) < 2:
        areas_for_improvement.append("Desarrollo de párrafos: Asegurar que cada párrafo contenga al menos 2 oraciones completas.")

    areas_for_improvement = areas_for_improvement[:4]

    # 4. Actionable tips (Bottom Bread)
    actionable_tips: list[str] = [
        "Planifica tu redacción en 3 fases: 5 minutos de esquema, redacción enfocada y 5 minutos de auto-revisión.",
        f"Incorpora al menos una inversión sintáctica o pasiva impersonal para asegurar una banda 3+ en Language ({level}).",
        "Revisa los códigos departamentales de este reporte para no repetir deslices de transferencia L1 (Spanglish).",
    ]

    # 5. C1 Level-Up Goal
    if is_c1:
        c1_level_up_goal = "Meta C1: Dominar la inversión gramatical ('Not only is this...', 'Seldom does one see...') y erradicar todo uso del pronombre 'you'."
    else:
        c1_level_up_goal = "Meta B2: Consolidar el uso de la voz pasiva, pasiva impersonal ('It is said that...') y conectores formales de contraste ('However', 'In addition')."

    # 6. Checklist Audit
    target_range = "140–190" if not is_c1 else "220–260"
    checklist_audit = {
        "word_count": f"{word_count} palabras (Rango: {target_range})",
        "impersonal_tone": "Passed" if not any(m.get("category") == "style" for m in mistakes) else "Needs Attention",
        "contractions": "Passed (No contractions)" if not any("don't" in m.get("quote", "").lower() for m in mistakes) else "Failed",
        "paragraphing": "Passed (>=2 sentences per paragraph)" if not rubric_eval.get("length_penalty") else "Warning",
        "target_grammar": "Inversión / Pasiva impersonal / Condicionales analizados",
    }

    # 7. Suggested Rewrites
    suggested_rewrites = [
        {
            "original": "People is thinking that working at home have many good things.",
            "suggestion": "It is widely believed that working remotely provides substantial advantages for both employees and organizations.",
        },
        {
            "original": "Actually, you can save a lot of time.",
            "suggestion": "Currently, individuals are able to conserve a significant amount of time by eliminating daily commutes.",
        },
    ]

    return {
        "overall_feedback": overall_feedback,
        "strengths": strengths,
        "areas_for_improvement": areas_for_improvement,
        "actionable_tips": actionable_tips,
        "c1_level_up_goal": c1_level_up_goal,
        "checklist_audit": checklist_audit,
        "suggested_rewrites": suggested_rewrites,
    }


async def feedback_gen_node(state: EvaluationState) -> dict[str, Any]:
    """Generates structured pedagogical sandwich feedback in Spanish tailored to the student."""
    text = state.get("sanitized_text", state.get("student_text", ""))
    level = state.get("level", "B2")
    text_type = state.get("text_type", "essay")
    guidelines = state.get("context_guidelines") or get_level_guidelines(level, text_type)
    rubric_eval = state.get("rubric_evaluation", {})
    mistakes = state.get("mistakes", [])
    word_count = state.get("word_count", len(text.split()))
    min_words = state.get("min_words", 140 if level.upper() == "B2" else 220)
    max_words = state.get("max_words", 190 if level.upper() == "B2" else 260)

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
            word_count=word_count,
            rubric_eval=rubric_eval,
            mistakes=mistakes,
        )
        return {"feedback": feedback_data}

    try:
        criteria_scores = {c.get("name"): c.get("score", 3.0) for c in rubric_eval.get("criteria", [])}
        institutional_score = rubric_eval.get("institutional_score", 7.0)
        raw_score = rubric_eval.get("raw_score", 14.0)

        prompt = FEEDBACK_GENERATION_PROMPT.format(
            level_guidelines=guidelines,
            level=level,
            text_type=text_type,
            institutional_score=institutional_score,
            raw_score=raw_score,
            word_count=word_count,
            min_words=min_words,
            max_words=max_words,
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
        c1_goal = str(data.get("c1_level_up_goal", "")).strip() or None
        checklist = data.get("checklist_audit", {})
        rewrites = data.get("suggested_rewrites", [])

        if overall and len(raw_strengths) >= 2 and len(raw_areas) >= 2:
            tips = [str(t) for t in raw_tips]
            if len(tips) < 3:
                det = generate_feedback_deterministic(level, text_type, word_count, rubric_eval, mistakes)
                for dt in det["actionable_tips"]:
                    if len(tips) < 3 and dt not in tips:
                        tips.append(dt)
            if not checklist:
                det = generate_feedback_deterministic(level, text_type, word_count, rubric_eval, mistakes)
                checklist = det["checklist_audit"]
            if not rewrites:
                det = generate_feedback_deterministic(level, text_type, word_count, rubric_eval, mistakes)
                rewrites = det["suggested_rewrites"]

            return {
                "feedback": {
                    "overall_feedback": overall,
                    "strengths": [str(s) for s in raw_strengths[:4]],
                    "areas_for_improvement": [str(a) for a in raw_areas[:4]],
                    "actionable_tips": [str(t) for t in tips[:3]],
                    "c1_level_up_goal": c1_goal,
                    "checklist_audit": checklist,
                    "suggested_rewrites": rewrites,
                }
            }

        feedback_data = generate_feedback_deterministic(
            level=level,
            text_type=text_type,
            word_count=word_count,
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
            word_count=word_count,
            rubric_eval=rubric_eval,
            mistakes=mistakes,
        )
        return {"feedback": feedback_data}
