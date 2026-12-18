"""Compiled LangGraph StateGraph for family_summary_graph (HW-AI-03).

Graph topology:
    START -> prepare_family_context -> generate_family_summary -> validate_family_summary
        --[pass]--> END
        --[retry (retry_count <= MAX_RETRIES)]--> generate_family_summary
        --[exhausted]--> END
"""

import time
from typing import Any, Final

from langgraph.graph import END, START, StateGraph

from app.core.exceptions import HomeworkGenerationError
from app.core.logging import logger
from app.graphs.family_summary.nodes import (
    generate_family_summary_node,
    prepare_family_context_node,
    validate_family_summary_node,
)
from app.graphs.family_summary.prompts import PROMPT_VERSION
from app.graphs.family_summary.state import FamilySummaryGraphState
from app.schemas.homework import FamilySummaryOutput, FamilySummaryRequest

MAX_RETRIES: Final[int] = 2


def route_after_validation(state: FamilySummaryGraphState | dict[str, Any]) -> str:
    """Route to END on pass/exhaustion, or back to generate_family_summary on retry."""
    if state.get("validation_passed", False):
        return END
    if int(state.get("retry_count", 0)) <= MAX_RETRIES:
        return "generate_family_summary"
    return END


def build_family_summary_graph() -> Any:
    """Construct and compile the 3-node family_summary_graph with bounded retries."""
    workflow = StateGraph(FamilySummaryGraphState)

    workflow.add_node("prepare_family_context", prepare_family_context_node)
    workflow.add_node("generate_family_summary", generate_family_summary_node)
    workflow.add_node("validate_family_summary", validate_family_summary_node)

    workflow.add_edge(START, "prepare_family_context")
    workflow.add_edge("prepare_family_context", "generate_family_summary")
    workflow.add_edge("generate_family_summary", "validate_family_summary")

    workflow.add_conditional_edges(
        "validate_family_summary",
        route_after_validation,
        {
            "generate_family_summary": "generate_family_summary",
            END: END,
        },
    )

    return workflow.compile()


family_summary_graph = build_family_summary_graph()


async def run_family_summary_pipeline(
    payload: FamilySummaryRequest,
) -> FamilySummaryOutput:
    """Execute family_summary_graph and return a validated British English FamilySummaryOutput."""
    start_time = time.perf_counter()

    initial_state: FamilySummaryGraphState = {
        "request": payload.model_dump(mode="json"),
        "prompt_version": PROMPT_VERSION,
        "retry_count": 0,
        "validation_errors": [],
        "validation_passed": False,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "estimated_cost_usd": 0.0,
        "estimated_cost_eur": 0.0,
    }

    final_state: FamilySummaryGraphState = await family_summary_graph.ainvoke(
        initial_state
    )
    latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

    final_output = final_state.get("final_output")
    if not final_output or not final_state.get("validation_passed", False):
        errors = list(final_state.get("validation_errors", []))
        retry_count = int(final_state.get("retry_count", 0))
        logger.error(
            "Family summary generation exhausted retries: level=%s retries=%d "
            "latency_ms=%.2f error_count=%d",
            payload.level_name,
            retry_count,
            latency_ms,
            len(errors),
        )
        raise HomeworkGenerationError(
            message="Could not generate a valid family summary after the permitted retries.",
            details={
                "retry_count": retry_count,
                "max_retries": MAX_RETRIES,
                "validation_errors": errors[:10],
                "prompt_version": final_state.get("prompt_version", PROMPT_VERSION),
                "latency_ms": latency_ms,
            },
        )

    validated = FamilySummaryOutput.model_validate(final_output)
    logger.info(
        "Family summary generated: level=%s days=%d model=%s prompt_version=%s "
        "retries=%d tokens=%d cost_eur=%.6f latency_ms=%.2f zdr=%s",
        payload.level_name,
        payload.days_practiced,
        validated.model_used,
        validated.prompt_version,
        int(final_state.get("retry_count", 0)),
        validated.token_usage.total_tokens,
        validated.token_usage.estimated_cost_eur,
        latency_ms,
        bool(final_state.get("zdr_enforced", True)),
    )
    return validated
