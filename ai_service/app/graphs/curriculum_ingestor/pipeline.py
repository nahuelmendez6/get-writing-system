"""Compiled LangGraph StateGraph for curriculum_ingestor_graph (HW-AI-04).

Topology (4 nodes, bounded retries <= 2):
    START -> extract_and_chunk -> generate_structure -> validate_contract
        --[pass]--> pedagogical_audit -> END
        --[retry (retry_count <= MAX_RETRIES)]--> generate_structure
        --[exhausted]--> END
"""

from __future__ import annotations

import time
from typing import Any, Final

from langgraph.graph import END, START, StateGraph

from app.core.exceptions import CurriculumIngestionError
from app.core.logging import logger
from app.graphs.curriculum_ingestor.nodes import (
    extract_and_chunk_node,
    generate_structure_node,
    pedagogical_audit_node,
    validate_contract_node,
)
from app.graphs.curriculum_ingestor.prompts import PROMPT_VERSION
from app.graphs.curriculum_ingestor.state import CurriculumIngestorGraphState
from app.schemas.curriculum_ingest import (
    CurriculumIngestRequest,
    CurriculumIngestResponse,
    CurriculumSeedSchema,
    ExtractionSummary,
)
from app.schemas.homework import HomeworkTokenUsage

MAX_RETRIES: Final[int] = 2


def route_after_contract_validation(
    state: CurriculumIngestorGraphState | dict[str, Any],
) -> str:
    """Route to pedagogical_audit on pass, generate_structure on retry, or END on exhaustion."""
    if state.get("validation_passed", False):
        return "pedagogical_audit"
    if int(state.get("retry_count", 0)) <= MAX_RETRIES:
        return "generate_structure"
    return END


def build_curriculum_ingestor_graph() -> Any:
    """Construct and compile the 4-node curriculum_ingestor_graph."""
    workflow = StateGraph(CurriculumIngestorGraphState)

    workflow.add_node("extract_and_chunk", extract_and_chunk_node)
    workflow.add_node("generate_structure", generate_structure_node)
    workflow.add_node("validate_contract", validate_contract_node)
    workflow.add_node("pedagogical_audit", pedagogical_audit_node)

    workflow.add_edge(START, "extract_and_chunk")
    workflow.add_edge("extract_and_chunk", "generate_structure")
    workflow.add_edge("generate_structure", "validate_contract")

    workflow.add_conditional_edges(
        "validate_contract",
        route_after_contract_validation,
        {
            "pedagogical_audit": "pedagogical_audit",
            "generate_structure": "generate_structure",
            END: END,
        },
    )
    workflow.add_edge("pedagogical_audit", END)

    return workflow.compile()


curriculum_ingestor_graph = build_curriculum_ingestor_graph()


async def run_curriculum_ingestion_pipeline(
    payload: CurriculumIngestRequest,
) -> CurriculumIngestResponse:
    """Execute curriculum_ingestor_graph and return a validated CurriculumIngestResponse."""
    start_time = time.perf_counter()

    initial_state: CurriculumIngestorGraphState = {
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

    final_state: CurriculumIngestorGraphState = await curriculum_ingestor_graph.ainvoke(
        initial_state
    )
    latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)

    final_seed_raw = final_state.get("final_seed")
    if not final_seed_raw or not final_state.get("validation_passed", False):
        errors = list(final_state.get("validation_errors", []))
        retry_count = int(final_state.get("retry_count", 0))
        logger.error(
            "Curriculum ingestion exhausted retries: profile=%s retries=%d "
            "latency_ms=%.2f error_count=%d",
            payload.profile.code,
            retry_count,
            latency_ms,
            len(errors),
        )
        raise CurriculumIngestionError(
            message="No se pudo generar un currículo válido tras los reintentos permitidos.",
            details={
                "retry_count": retry_count,
                "max_retries": MAX_RETRIES,
                "validation_errors": errors[:15],
                "prompt_version": final_state.get("prompt_version", PROMPT_VERSION),
                "latency_ms": latency_ms,
            },
        )

    seed = CurriculumSeedSchema.model_validate(final_seed_raw)
    extraction_summary = ExtractionSummary.model_validate(
        final_state["extraction_summary"]
    )
    token_usage = HomeworkTokenUsage(
        input_tokens=int(final_state.get("input_tokens", 0)),
        output_tokens=int(final_state.get("output_tokens", 0)),
        total_tokens=int(final_state.get("total_tokens", 0)),
        estimated_cost_usd=float(final_state.get("estimated_cost_usd", 0.0)),
        estimated_cost_eur=float(final_state.get("estimated_cost_eur", 0.0)),
    )
    model_used = str(final_state.get("model_used", "mock"))
    warnings = list(final_state.get("audit_warnings", []))

    logger.info(
        "Curriculum ingestion completed: profile=%s units=%d items=%d model=%s "
        "retries=%d tokens=%d cost_usd=%.6f warnings=%d latency_ms=%.2f zdr=%s",
        seed.profile.code,
        len(seed.units),
        sum(len(u.items) for u in seed.units),
        model_used,
        int(final_state.get("retry_count", 0)),
        token_usage.total_tokens,
        token_usage.estimated_cost_usd,
        len(warnings),
        latency_ms,
        bool(final_state.get("zdr_enforced", True)),
    )

    return CurriculumIngestResponse(
        seed_json=seed,
        extraction_summary=extraction_summary,
        warnings=warnings,
        model_used=model_used,
        prompt_version=str(final_state.get("prompt_version", PROMPT_VERSION)),
        token_usage=token_usage,
    )
