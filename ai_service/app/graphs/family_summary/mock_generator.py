"""Deterministic, warm, factual British English generator for mock mode (HW-AI-03)."""

from typing import Any

from app.schemas.homework import FamilySummaryRequest


def _join_english_list(items: list[str], max_items: int = 3) -> str:
    trimmed = [item.strip() for item in items if item.strip()][:max_items]
    if not trimmed:
        return ""
    if len(trimmed) == 1:
        return trimmed[0]
    if len(trimmed) == 2:
        return f"{trimmed[0]} and {trimmed[1]}"
    return f"{', '.join(trimmed[:-1])} and {trimmed[-1]}"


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
            f"At dinner, ask {first_name} for two things they mustn't do "
            "at home and two things they don't have to do on Saturday."
        )
    if "shop" in combined or "food" in combined or "some" in combined or "request" in combined:
        return (
            f"Play shop for 2 minutes at snack time: ask {first_name} "
            "to request something by saying 'Can I have some..., please?'."
        )
    if "story" in combined or "past" in combined or "verb" in combined:
        return (
            f"Before bedtime, ask {first_name} to tell you in two short "
            "English sentences about something fun they did yesterday."
        )
    primary_topic = (review_topics or topics)[0]
    return (
        f"Take 2 minutes at snack time to ask {first_name} to teach you "
        f"three words or examples from {primary_topic}."
    )


def generate_mock_family_summary(
    request: FamilySummaryRequest,
    *,
    sanitized_topics: list[str],
    sanitized_mastered: list[str],
    sanitized_review: list[str],
    sanitized_traps: list[str],
) -> dict[str, Any]:
    """Generate a concise (<40s mobile read), warm, 100% factual British English summary."""
    name = request.student_first_name
    topics_text = _join_english_list(sanitized_topics)

    # Block 1: what_we_worked_on (clear, jargon-free)
    what_we_worked_on = (
        f"In {request.level_name} ({request.week_label}) we practised "
        f"{topics_text} through short, everyday activities."
    )

    # Block 2: effort_and_consistency (empathetic, guilt-free on 0-1 days, celebratory on 5)
    if request.days_practiced == 0:
        effort_and_consistency = (
            f"This week {name} could not log in for the short sessions — "
            "no worries at all! Picking back up with just 5 minutes a day next week "
            "will help them settle into a relaxed rhythm."
        )
    elif request.days_practiced == 1:
        effort_and_consistency = (
            f"{name} took the first step with 1 day of practice "
            f"({request.total_minutes} min). Great start! Adding a couple of "
            "short sessions next week will build the habit without any pressure."
        )
    elif request.days_practiced >= 5:
        streak_part = (
            f" and is on a {request.current_streak}-day streak"
            if request.current_streak >= 2
            else ""
        )
        effort_and_consistency = (
            f"Fantastic week of consistency! {name} practised on "
            f"{request.days_practiced} days ({request.total_minutes} min in total)"
            f"{streak_part}, showing a brilliant daily habit."
        )
    else:
        effort_and_consistency = (
            f"{name} practised on {request.days_practiced} days this week "
            f"({request.total_minutes} min in total). Keeping up these short "
            "sessions helps English sink in naturally."
        )

    # Block 3: strengths_and_next_steps (strictly faithful to quiz & mastered/review lists)
    parts: list[str] = []
    if request.friday_quiz_score is not None:
        score_str = (
            f"{int(round(request.friday_quiz_score))}%"
            if request.friday_quiz_score.is_integer()
            else f"{request.friday_quiz_score:.1f}%"
        )
        parts.append(f"On Friday's Mini-Quiz they scored {score_str}.")

    if sanitized_mastered:
        parts.append(
            f"They are already confident with {_join_english_list(sanitized_mastered, max_items=2)}."
        )

    if sanitized_review:
        parts.append(
            f"Next week we will automatically reinforce "
            f"{_join_english_list(sanitized_review, max_items=2)}."
        )
    elif request.days_practiced == 0:
        parts.append(
            "Next week we will revisit these topics little by little with "
            "short exercises tailored to their pace."
        )
    elif not sanitized_mastered:
        parts.append(
            "We will keep consolidating these topics automatically with spaced "
            "revision next week."
        )
    else:
        parts.append(
            "We will continue reinforcing what they have learnt with short revision sessions next week."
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
