"""Compiled LangGraph StateGraph for homework_generator_graph (HW-AI-02).

Graph topology:
    START -> prepare_syllabus_context -> generate_pack -> deterministic_validator
        --[pass]--> pedagogical_guardrail
            --[pass]--> END
            --[retry (retry_count <= MAX_RETRIES)]--> generate_pack
            --[exhausted]--> END
        --[retry (retry_count <= MAX_RETRIES)]--> generate_pack
        --[exhausted]--> END
"""

import time
from typing import Any, Final

from langgraph.graph import END, START, StateGraph

from app.core.exceptions import HomeworkGenerationError
from app.core.logging import logger
from app.graphs.homework_generator.nodes import (
    deterministic_validator_node,
    generate_pack_node,
    pedagogical_guardrail_node,
    prepare_syllabus_context_node,
)
from app.graphs.homework_generator.prompts import PROMPT_VERSION
from app.graphs.homework_generator.state import HomeworkGraphState
from app.schemas.homework import HomeworkGenerationRequest, HomeworkPackOutput

MAX_RETRIES: Final[int] = 2


def route_after_deterministic(state: HomeworkGraphState | dict[str, Any]) -> str:
    """Route to pedagogical_guardrail on pass, generate_pack on retry, or END if exhausted."""
    if state.get("deterministic_passed", False):
        return "pedagogical_guardrail"
    if int(state.get("retry_count", 0)) <= MAX_RETRIES:
        return "generate_pack"
    return END


def route_after_guardrail(state: HomeworkGraphState | dict[str, Any]) -> str:
    """Route to END on pass/exhaustion, or back to generate_pack when retries remain."""
    if state.get("guardrail_passed", False):
        return END
    if int(state.get("retry_count", 0)) <= MAX_RETRIES:
        return "generate_pack"
    return END


def build_homework_generator_graph() -> Any:
    """Construct and compile the 4-node homework_generator_graph with bounded retries."""
    workflow = StateGraph(HomeworkGraphState)

    workflow.add_node("prepare_syllabus_context", prepare_syllabus_context_node)
    workflow.add_node("generate_pack", generate_pack_node)
    workflow.add_node("deterministic_validator", deterministic_validator_node)
    workflow.add_node("pedagogical_guardrail", pedagogical_guardrail_node)

    workflow.add_edge(START, "prepare_syllabus_context")
    workflow.add_edge("prepare_syllabus_context", "generate_pack")
    workflow.add_edge("generate_pack", "deterministic_validator")

    workflow.add_conditional_edges(
        "deterministic_validator",
        route_after_deterministic,
        {
            "pedagogical_guardrail": "pedagogical_guardrail",
            "generate_pack": "generate_pack",
            END: END,
        },
    )

    workflow.add_conditional_edges(
        "pedagogical_guardrail",
        route_after_guardrail,
        {
            "generate_pack": "generate_pack",
            END: END,
        },
    )

    return workflow.compile()


homework_generator_graph = build_homework_generator_graph()


async def run_homework_generator_pipeline(
    payload: HomeworkGenerationRequest,
) -> HomeworkPackOutput:
    """Execute homework_generator_graph and return a validated, safe HomeworkPackOutput."""
    start_time = time.perf_counter()

    initial_state: HomeworkGraphState = {
        "request": payload.model_dump(mode="json"),
        "prompt_version": PROMPT_VERSION,
        "retry_count": 0,
        "validation_errors": [],
        "deterministic_passed": False,
        "guardrail_passed": False,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "estimated_cost_usd": 0.0,
        "estimated_cost_eur": 0.0,
    }

    final_state: HomeworkGraphState = await homework_generator_graph.ainvoke(
        initial_state
    )
    latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

    final_output = final_state.get("final_output")
    if not final_output or not final_state.get("guardrail_passed", False):
        errors = list(final_state.get("validation_errors", []))
        retry_count = int(final_state.get("retry_count", 0))
        logger.error(
            "Homework generation exhausted retries: profile=%s pack_type=%s band=%s "
            "retries=%d latency_ms=%.2f error_count=%d",
            payload.profile.code,
            payload.pack_type,
            payload.difficulty_band,
            retry_count,
            latency_ms,
            len(errors),
        )
        raise HomeworkGenerationError(
            details={
                "retry_count": retry_count,
                "max_retries": MAX_RETRIES,
                "validation_errors": errors[:10],
                "prompt_version": final_state.get("prompt_version", PROMPT_VERSION),
                "latency_ms": latency_ms,
            }
        )

    validated = HomeworkPackOutput.model_validate(final_output)
    logger.info(
        "Homework pack generated: profile=%s pack_type=%s band=%s exercises=%d "
        "model=%s prompt_version=%s retries=%d tokens=%d cost_eur=%.6f latency_ms=%.2f zdr=%s",
        payload.profile.code,
        payload.pack_type,
        payload.difficulty_band,
        len(validated.exercises),
        validated.model_used,
        validated.prompt_version,
        int(final_state.get("retry_count", 0)),
        validated.token_usage.total_tokens,
        validated.token_usage.estimated_cost_eur,
        latency_ms,
        bool(final_state.get("zdr_enforced", True)),
    )
    return validated
