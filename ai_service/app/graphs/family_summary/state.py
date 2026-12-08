"""State definition for the LangGraph family_summary_graph (HW-AI-03)."""

from typing import Any, TypedDict


class FamilySummaryGraphState(TypedDict, total=False):
    """Isolated state schema for generating weekly Spanish family summaries."""

    request: dict[str, Any]
    prompt_version: str
    system_prompt: str
    assembled_prompt: str
    sanitized_topics: list[str]
    sanitized_mastered: list[str]
    sanitized_review: list[str]
    sanitized_traps: list[str]
    draft_summary: dict[str, Any] | None
    validation_errors: list[str]
    retry_count: int
    validation_passed: bool
    final_output: dict[str, Any] | None
    model_used: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    estimated_cost_eur: float
    zdr_enforced: bool
