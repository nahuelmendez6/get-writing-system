"""Deterministic, warm, factual Spanish generator for mock mode (HW-AI-03)."""

from typing import Any

from app.schemas.homework import FamilySummaryRequest


def _join_spanish_list(items: list[str], max_items: int = 3) -> str:
    trimmed = [item.strip() for item in items if item.strip()][:max_items]
    if not trimmed:
        return ""
    if len(trimmed) == 1:
        return trimmed[0]
    if len(trimmed) == 2:
        return f"{trimmed[0]} y {trimmed[1]}"
    return f"{', '.join(trimmed[:-1])} y {trimmed[-1]}"


def _pick_home_tip(
    *,
    topics: list[str],
    review_topics: list[str],
    traps: list[str],
    first_name: str,
) -> str:
    combined = " ".join(topics + review_topics + traps).lower()
    if "mustn" in combined or "have to" in combined or "duties" in combined:
        return (
            f"En la cena, pregúntale a {first_name} dos cosas que mustn't hacer "
            "en casa y dos que doesn't have to hacer el sábado."
        )
    if "shop" in combined or "food" in combined or "some" in combined or "request" in combined:
        return (
            f"Jugad 2 minutos a la tienda en la merienda: pídele a {first_name} "
            "que pida algo diciendo 'Can I have some..., please?'."
        )
    if "story" in combined or "past" in combined or "verb" in combined:
        return (
            f"Antes de dormir, pídele a {first_name} que te cuente en dos frases "
            "cortas en inglés algo divertido que hizo ayer."
        )
    primary_topic = (review_topics or topics)[0]
    return (
        f"Durante 2 minutos en la merienda, pídele a {first_name} que te enseñe "
        f"tres palabras o ejemplos de {primary_topic}."
    )


def generate_mock_family_summary(
    request: FamilySummaryRequest,
    *,
    sanitized_topics: list[str],
    sanitized_mastered: list[str],
    sanitized_review: list[str],
    sanitized_traps: list[str],
) -> dict[str, Any]:
    """Generate a concise (<40s mobile read), warm, 100% factual Spanish summary."""
    name = request.student_first_name
    topics_text = _join_spanish_list(sanitized_topics)

    # Block 1: what_we_worked_on (clear, jargon-free)
    what_we_worked_on = (
        f"En {request.level_name} ({request.week_label}) hemos practicado "
        f"{topics_text} con actividades breves y cotidianas."
    )

    # Block 2: effort_and_consistency (empathetic, guilt-free on 0-1 days, celebratory on 5)
    if request.days_practiced == 0:
        effort_and_consistency = (
            f"Esta semana {name} no ha podido conectarse a las tandas cortas; "
            "¡no pasa nada! Retomar con solo 5 minutos al día la próxima semana "
            "le ayudará a coger ritmo con tranquilidad."
        )
    elif request.days_practiced == 1:
        effort_and_consistency = (
            f"{name} ha dado el primer paso con 1 día de práctica "
            f"({request.total_minutes} min). ¡Gran comienzo! Añadir un par de "
            "tandas cortas la semana que viene consolidará el hábito sin agobios."
        )
    elif request.days_practiced >= 5:
        streak_part = (
            f" y mantiene una racha de {request.current_streak} días"
            if request.current_streak >= 2
            else ""
        )
        effort_and_consistency = (
            f"¡Semana fantástica de constancia! {name} ha practicado "
            f"{request.days_practiced} días ({request.total_minutes} min en total)"
            f"{streak_part}, demostrando un hábito diario excelente."
        )
    else:
        effort_and_consistency = (
            f"{name} ha practicado {request.days_practiced} días esta semana "
            f"({request.total_minutes} min en total). Mantener estas tandas breves "
            "hace que el inglés se asiente de forma muy natural."
        )

    # Block 3: strengths_and_next_steps (strictly faithful to quiz & mastered/review lists)
    parts: list[str] = []
    if request.friday_quiz_score is not None:
        score_str = (
            f"{int(round(request.friday_quiz_score))}%"
            if request.friday_quiz_score.is_integer()
            else f"{request.friday_quiz_score:.1f}%"
        )
        parts.append(f"En el Mini-Quiz del viernes obtuvo {score_str}.")

    if sanitized_mastered:
        parts.append(
            f"Ya domina con soltura {_join_spanish_list(sanitized_mastered, max_items=2)}."
        )

    if sanitized_review:
        parts.append(
            f"La próxima semana reforzaremos automáticamente "
            f"{_join_spanish_list(sanitized_review, max_items=2)}."
        )
    elif request.days_practiced == 0:
        parts.append(
            "La próxima semana retomaremos estos contenidos poco a poco con "
            "ejercicios breves adaptados a su ritmo."
        )
    elif not sanitized_mastered:
        parts.append(
            "Seguiremos consolidando estos temas automáticamente con repaso "
            "espaciado la próxima semana."
        )
    else:
        parts.append(
            "Seguiremos afianzando lo aprendido con breves repasos la próxima semana."
        )

    strengths_and_next_steps = " ".join(parts)

    # Block 4: home_tip_2min
    home_tip_2min = _pick_home_tip(
        topics=sanitized_topics,
        review_topics=sanitized_review,
        traps=sanitized_traps,
        first_name=name,
    )

    return {
        "what_we_worked_on": what_we_worked_on,
        "effort_and_consistency": effort_and_consistency,
        "strengths_and_next_steps": strengths_and_next_steps,
        "home_tip_2min": home_tip_2min,
    }
