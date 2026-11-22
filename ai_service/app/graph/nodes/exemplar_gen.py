from typing import Any

from app.core.config import settings
from app.core.llm_client import get_llm_client
from app.core.logging import logger
from app.graph.prompts.templates import (
    EXEMPLAR_GENERATION_PROMPT,
    get_level_guidelines,
)
from app.graph.state import EvaluationState


def generate_mock_exemplar(text: str, level: str, text_type: str) -> str:
    """Produce an exemplary Band 5 version preserving main ideas with elevated vocabulary."""
    cleaned = text.strip()
    if not cleaned:
        return "Exemplary model cannot be generated for empty text."

    # Exemplary transformation model template
    if level.upper() == "C1":
        intro = (
            f"Undeniably, when considering the focal theme of this {text_type}, "
            "one must acknowledge the nuanced interplay of societal factors. "
        )
        conclusion = (
            " In light of the aforementioned arguments, it is manifest that "
            "implementing strategic initiatives remains imperative."
        )
    else:
        intro = (
            f"In recent years, the discussion surrounding this {text_type} "
            "has gained significant prominence. "
        )
        conclusion = (
            " Taking all points into consideration, it is evident that "
            "striking a balance is the most effective approach moving forward."
        )

    # Clean known common errors from student text to build exemplar
    replacements = [
        ("the technology", "technology"),
        ("informations", "information"),
        ("people is", "people are"),
        ("I am agree", "I agree"),
        ("definitly", "definitely"),
        ("untill", "until"),
    ]
    transformed = cleaned
    for src, dst in replacements:
        transformed = transformed.replace(src, dst)

    return f"{intro}{transformed}{conclusion}"


async def exemplar_gen_node(state: EvaluationState) -> dict[str, Any]:
    """Generates an exemplary Band 5 rewritten text representing upper-tier mastery."""
    text = state.get("sanitized_text", state.get("student_text", ""))
    level = state.get("level", "B2")
    text_type = state.get("text_type", "essay")
    task_prompt = state.get("task_prompt", "Cambridge Writing Assessment Task")
    guidelines = state.get("context_guidelines") or get_level_guidelines(level)

    logger.info("Running exemplar_gen_node for level %s (%s, provider=%s)", level, text_type, settings.LLM_PROVIDER)

    if settings.LLM_PROVIDER == "mock" or not text.strip():
        exemplar = generate_mock_exemplar(text, level, text_type)
        return {"exemplar_model": exemplar}

    try:
        client = get_llm_client()
        prompt = EXEMPLAR_GENERATION_PROMPT.format(
            level_guidelines=guidelines,
            task_prompt=task_prompt,
            text_type=text_type,
            level=level,
            student_text=text,
        )
        data = await client.generate_json(prompt, temperature=0.3)
        exemplar = str(data.get("exemplar_model", "")).strip()
        if not exemplar:
            exemplar = generate_mock_exemplar(text, level, text_type)
        return {"exemplar_model": exemplar}

    except Exception as exc:
        logger.error(
            "LLM exemplar generation failed for %s: %s. Using deterministic fallback.",
            state.get("submission_id"),
            exc,
        )
        exemplar = generate_mock_exemplar(text, level, text_type)
        return {"exemplar_model": exemplar}
