"""LangGraph curriculum ingestion pipeline (HW-AI-04)."""

from app.graphs.curriculum_ingestor.pipeline import (
    curriculum_ingestor_graph,
    run_curriculum_ingestion_pipeline,
)

__all__ = [
    "curriculum_ingestor_graph",
    "run_curriculum_ingestion_pipeline",
]
