"""State definition for the LangGraph homework_generator_graph pipeline."""

from typing import Any, TypedDict


class HomeworkGraphState(TypedDict, total=False):
    """Typed state flowing through the 4 nodes of homework_generator_graph."""

    # Input contract (serialized HomeworkGenerationRequest, strictly zero-PII)
    request: dict[str, Any]

    # Node 1 (prepare_syllabus_context) outputs
    prompt_version: str
    system_prompt: str
    assembled_prompt: str
    sanitized_teacher_notes: str | None
    sanitized_previous_prompts: list[str]
    sanitized_pii_count: int

    # Node 2 (generate_pack) outputs
    draft_pack: dict[str, Any] | None
    model_used: str

    # Node 3 & Node 4 (deterministic_validator & pedagogical_guardrail) outputs
    validation_errors: list[str]
    deterministic_passed: bool
    guardrail_passed: bool
    retry_count: int

    # Final validated HomeworkPackOutput dictionary
    final_output: dict[str, Any] | None

    # BE-14 observability & ZDR compliance metrics (accumulated across retries)
    input_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    estimated_cost_eur: float
    latency_ms: float
    zdr_enforced: bool
