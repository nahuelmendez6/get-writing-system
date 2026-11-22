import re
from typing import Any

from app.core.config import settings
from app.core.llm_client import get_llm_client
from app.core.logging import logger
from app.graph.prompts.templates import WRITING_ANALYSIS_PROMPT, get_level_guidelines
from app.graph.state import EvaluationState

VALID_CATEGORIES = {"grammar", "spelling", "punctuation", "vocabulary", "style"}


def mock_analyze_writing(text: str) -> list[dict[str, Any]]:
    """Deterministic rule-based mistake detection for development and mock mode."""
    mistakes: list[dict[str, Any]] = []

    patterns: list[tuple[str, str, str, str]] = [
        (
            r"\bthe technology\b",
            "technology",
            "grammar",
            "El sustantivo 'technology' en sentido general no requiere artículo determinado.",
        ),
        (
            r"\binformations\b",
            "information",
            "vocabulary",
            "'Information' es un sustantivo incontable en inglés y no tiene forma plural.",
        ),
        (
            r"\bpeople is\b",
            "people are",
            "grammar",
            "'People' es un sustantivo plural y requiere el verbo en plural 'are'.",
        ),
        (
            r"\bI am agree\b",
            "I agree",
            "grammar",
            "En inglés 'agree' es un verbo, por lo que se dice 'I agree' y no 'I am agree'.",
        ),
        (
            r"\bdefinitly\b",
            "definitely",
            "spelling",
            "Error ortográfico común: se escribe 'definitely' con 'i'.",
        ),
        (
            r"\buntill\b",
            "until",
            "spelling",
            "Error ortográfico: 'until' se escribe con una sola 'l'.",
        ),
    ]

    err_count = 1
    for pat, corr, cat, expl in patterns:
        for match in re.finditer(pat, text, re.IGNORECASE):
            mistakes.append(
                {
                    "id": f"err-{err_count}",
                    "start_index": match.start(),
                    "end_index": match.end(),
                    "quote": match.group(),
                    "correction": corr,
                    "category": cat,
                    "explanation": expl,
                }
            )
            err_count += 1

    return mistakes


async def writing_analysis_node(state: EvaluationState) -> dict[str, Any]:
    """Analyzes student text identifying orthographic, grammatical, and lexical errors."""
    text = state.get("sanitized_text", state.get("student_text", ""))
    level = state.get("level", "B2")
    text_type = state.get("text_type", "essay")
    task_prompt = state.get("task_prompt", "Cambridge Writing Assessment Task")
    guidelines = state.get("context_guidelines") or get_level_guidelines(level)

    logger.info(
        "Running writing_analysis_node for submission %s (provider=%s)",
        state.get("submission_id"),
        settings.LLM_PROVIDER,
    )

    if settings.LLM_PROVIDER == "mock" or not text.strip():
        mistakes = mock_analyze_writing(text)
        return {"mistakes": mistakes}

    # Real LLM Writing Analysis
    try:
        client = get_llm_client()
        prompt = WRITING_ANALYSIS_PROMPT.format(
            level_guidelines=guidelines,
            task_prompt=task_prompt,
            text_type=text_type,
            student_text=text,
        )
        data = await client.generate_json(prompt, temperature=0.1)
        raw_mistakes = data.get("mistakes", [])

        mistakes = []
        err_idx = 1
        for item in raw_mistakes:
            if not isinstance(item, dict):
                continue
            quote = str(item.get("quote", "")).strip()
            if not quote:
                continue

            corr = str(item.get("correction", "")).strip()
            cat = str(item.get("category", "grammar")).lower().strip()
            if cat not in VALID_CATEGORIES:
                cat = "grammar"
            expl = str(item.get("explanation", "Revisa este fragmento.")).strip()

            start = int(item.get("start_index", 0))
            end = int(item.get("end_index", 0))

            # Calibrate indices against exact text
            if start < 0 or end > len(text) or text[start:end] != quote:
                pos = text.find(quote)
                if pos != -1:
                    start = pos
                    end = pos + len(quote)
                else:
                    pos_lower = text.lower().find(quote.lower())
                    if pos_lower != -1:
                        start = pos_lower
                        end = pos_lower + len(quote)
                        quote = text[start:end]
                    else:
                        # Quote not found in text; skip to keep annotation indices accurate
                        continue

            mistakes.append(
                {
                    "id": f"err-{err_idx}",
                    "start_index": start,
                    "end_index": end,
                    "quote": quote,
                    "correction": corr,
                    "category": cat,
                    "explanation": expl,
                }
            )
            err_idx += 1

        logger.info(
            "writing_analysis_node: Found %d mistakes via %s",
            len(mistakes),
            settings.LLM_PROVIDER,
        )
        return {"mistakes": mistakes}

    except Exception as exc:
        logger.error(
            "LLM writing analysis failed for %s: %s. Using deterministic fallback.",
            state.get("submission_id"),
            exc,
        )
        mistakes = mock_analyze_writing(text)
        return {"mistakes": mistakes}
