import re
from typing import Any

from app.core.config import settings
from app.core.llm_client import get_llm_client
from app.core.logging import logger
from app.graph.prompts.templates import WRITING_ANALYSIS_PROMPT, get_level_guidelines
from app.graph.state import EvaluationState

VALID_CATEGORIES = {"grammar", "spelling", "punctuation", "vocabulary", "style"}


def mock_analyze_writing(text: str, level: str = "B2") -> tuple[list[dict[str, Any]], list[str]]:
    """Deterministic rule-based mistake detection applying departmental FCE/CAE codes."""
    mistakes: list[dict[str, Any]] = []
    praise_highlights: list[str] = []

    is_c1 = level.upper() in ("C1", "C2")

    patterns: list[tuple[str, str, str, str, str]] = [
        (
            r"\bthe technology\b",
            "technology",
            "grammar",
            "GR" if not is_c1 else "GR",
            "The noun 'technology' used in a general sense does not take the definite article.",
        ),
        (
            r"\binformations\b",
            "information",
            "vocabulary",
            "[WW]" if not is_c1 else "WW",
            "'Information' is an uncountable noun in English and has no plural form.",
        ),
        (
            r"\bpeople is\b",
            "people are",
            "grammar",
            "[GR]" if not is_c1 else "GR",
            "'People' is a plural noun and requires the plural verb 'are' (Subject-Verb Agreement).",
        ),
        (
            r"\bI am agree\b",
            "I agree",
            "grammar",
            "[GR]" if not is_c1 else "GR",
            "In English 'agree' is a verb: use 'I agree', not 'I am agree' (L1 interference).",
        ),
        (
            r"\bdefinitly\b",
            "definitely",
            "spelling",
            "[SP]" if not is_c1 else "SP",
            "Spelling mistake: 'definitely' is spelt with an 'i'.",
        ),
        (
            r"\buntill\b",
            "until",
            "spelling",
            "[SP]" if not is_c1 else "SP",
            "Spelling mistake: 'until' is spelt with a single 'l'.",
        ),
        (
            r"\bactually\b",
            "currently",
            "vocabulary",
            "[WW] (Spanglish)" if not is_c1 else "WW (False Friend)",
            "False friend: 'actually' means 'in fact'. Use 'currently' or 'at present' to mean 'nowadays'.",
        ),
        (
            r"\bdon't\b|\bcan't\b|\bwon't\b|\bit's\b",
            "do not / cannot / it is",
            "style",
            "[INF]" if not is_c1 else "INF",
            "Zero tolerance for contractions in formal/academic writing.",
        ),
        (
            r"\byou\b|\byour\b",
            "individuals / society / one",
            "style",
            "[INF]" if not is_c1 else "INF (The Formal Wall)",
            "Avoid the direct pronoun 'you/your' to maintain an objective, impersonal register.",
        ),
    ]

    err_count = 1
    for pat, corr, cat, code, expl in patterns:
        for match in re.finditer(pat, text, re.IGNORECASE):
            mistakes.append(
                {
                    "id": f"err-{err_count}",
                    "start_index": match.start(),
                    "end_index": match.end(),
                    "quote": match.group(),
                    "correction": corr,
                    "category": cat,
                    "code": code,
                    "explanation": f"{code}: {expl}",
                }
            )
            err_count += 1

    # Praise detection
    praise_patterns = [
        (r"\bnot only\b.*?\bbut also\b", "✓ Excellent syntactic inversion / advanced emphatic structure."),
        (r"\bit is widely believed that\b", "✓ Well-articulated impersonal passive."),
        (r"\bhaving considered\b", "✓ Elegant participle clause to open a paragraph."),
        (r"\bfurthermore\b|\bmoreover\b|\bnevertheless\b", "✓ High-level formal discourse linker."),
    ]
    for pat, desc in praise_patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            praise_highlights.append(f"{desc} Excerpt: '{m.group()}'")

    if not praise_highlights:
        praise_highlights.append("✓ Good attempt at paragraph organisation and logical argumentation.")

    return mistakes, praise_highlights


async def writing_analysis_node(state: EvaluationState) -> dict[str, Any]:
    """Analyzes student text identifying orthographic, grammatical, and lexical errors with departmental codes."""
    text = state.get("sanitized_text", state.get("student_text", ""))
    level = state.get("level", "B2")
    text_type = state.get("text_type", "essay")
    task_prompt = state.get("task_prompt", "Cambridge Writing Assessment Task")
    guidelines = state.get("context_guidelines") or get_level_guidelines(level, text_type)
    word_count = state.get("word_count", len(text.split()))

    logger.info(
        "Running writing_analysis_node for submission %s (level=%s, type=%s, provider=%s)",
        state.get("submission_id"),
        level,
        text_type,
        settings.LLM_PROVIDER,
    )

    if settings.LLM_PROVIDER == "mock" or not text.strip():
        mistakes, praise = mock_analyze_writing(text, level)
        return {"mistakes": mistakes, "praise_highlights": praise}

    # Real LLM Writing Analysis
    try:
        client = get_llm_client()
        prompt = WRITING_ANALYSIS_PROMPT.format(
            level_guidelines=guidelines,
            task_prompt=task_prompt,
            text_type=text_type,
            level=level,
            word_count=word_count,
            student_text=text,
        )
        data = await client.generate_json(prompt, temperature=0.1)
        raw_mistakes = data.get("mistakes", [])
        praise = data.get("praise_highlights", [])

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
            code = str(item.get("code", "[WW]")).strip()
            expl = str(item.get("explanation", "Please review this excerpt.")).strip()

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
                        continue

            mistakes.append(
                {
                    "id": f"err-{err_idx}",
                    "start_index": start,
                    "end_index": end,
                    "quote": quote,
                    "correction": corr,
                    "category": cat,
                    "code": code,
                    "explanation": expl,
                }
            )
            err_idx += 1

        if not praise:
            _, praise = mock_analyze_writing(text, level)

        logger.info(
            "writing_analysis_node: Found %d mistakes, %d praise highlights via %s",
            len(mistakes),
            len(praise),
            settings.LLM_PROVIDER,
        )
        return {"mistakes": mistakes, "praise_highlights": praise}

    except Exception as exc:
        logger.error(
            "LLM writing analysis failed for %s: %s. Using deterministic fallback.",
            state.get("submission_id"),
            exc,
        )
        mistakes, praise = mock_analyze_writing(text, level)
        return {"mistakes": mistakes, "praise_highlights": praise}
