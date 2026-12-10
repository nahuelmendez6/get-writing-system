"""TypedDict state definition for curriculum_ingestor_graph (HW-AI-04)."""

from typing import Any, TypedDict


class CurriculumIngestorGraphState(TypedDict, total=False):
    """State passed across the 4 LangGraph nodes of curriculum_ingestor_graph."""

    request: dict[str, Any]
    prompt_version: str

    # Node 1 (extract_and_chunk) outputs
    extracted_documents: list[dict[str, Any]]
    extraction_summary: dict[str, Any]
    extraction_warnings: list[str]
    indexed_source_context: str
    chunk_count: int
    used_map_reduce: bool

    # Node 2 (generate_structure) outputs
    draft_seed: dict[str, Any] | None
    model_used: str

    # Node 3 (validate_contract) outputs
    validation_passed: bool
    validation_errors: list[str]
    retry_count: int

    # Node 4 (pedagogical_audit) outputs
    audit_warnings: list[str]
    final_seed: dict[str, Any] | None

    # BE-14 observability & ZDR compliance
    input_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    estimated_cost_eur: float
    zdr_enforced: bool
