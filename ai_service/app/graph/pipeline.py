import time
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.core.config import settings
from app.core.logging import logger
from app.core.token_counter import TokenCounter
from app.graph.nodes.ai_detector import ai_detector_node
from app.graph.nodes.context_prep import context_prep_node
from app.graph.nodes.exemplar_gen import exemplar_gen_node
from app.graph.nodes.feedback_gen import feedback_gen_node
from app.graph.nodes.ocr_transcription import ocr_transcription_node
from app.graph.nodes.rubric_eval import rubric_eval_node
from app.graph.nodes.validator import validator_node
from app.graph.nodes.writing_analysis import writing_analysis_node
from app.graph.state import EvaluationState
from app.schemas.request import EvaluationRequest
from app.schemas.response import (
    AIDetectionResult,
    EvaluationResponse,
    MistakeAnnotation,
    PedagogicalFeedback,
    RubricEvaluation,
    TokenUsageMetrics,
)


def should_continue_or_retry(state: EvaluationState | dict[str, Any]) -> str:
    """Route to END if validated, otherwise loop back to writing analysis for retry."""
    if state.get("validation_passed", False):
        return END
    logger.info("Routing back to writing_analysis for retry attempt")
    return "writing_analysis"


def build_evaluation_graph() -> Any:
    """Construct and compile the 8-node LangGraph evaluation StateGraph."""
    workflow = StateGraph(EvaluationState)

    # 1. Add nodes
    workflow.add_node("ocr_transcription", ocr_transcription_node)
    workflow.add_node("context_prep", context_prep_node)
    workflow.add_node("writing_analysis", writing_analysis_node)
    workflow.add_node("exemplar_gen", exemplar_gen_node)
    workflow.add_node("rubric_eval", rubric_eval_node)
    workflow.add_node("feedback_gen", feedback_gen_node)
    workflow.add_node("ai_detector", ai_detector_node)
    workflow.add_node("validator", validator_node)

    # 2. Add edges with parallel analysis phase
    workflow.add_edge(START, "ocr_transcription")
    workflow.add_edge("ocr_transcription", "context_prep")
    workflow.add_edge("context_prep", "writing_analysis")
    workflow.add_edge("context_prep", "exemplar_gen")
    workflow.add_edge("context_prep", "rubric_eval")
    workflow.add_edge("context_prep", "ai_detector")
    workflow.add_edge(
        ["writing_analysis", "exemplar_gen", "rubric_eval", "ai_detector"],
        "feedback_gen",
    )
    workflow.add_edge("feedback_gen", "validator")

    # 3. Add conditional edge for validation and retry loop
    workflow.add_conditional_edges(
        "validator",
        should_continue_or_retry,
        {
            "writing_analysis": "writing_analysis",
            END: END,
        },
    )

    return workflow.compile()


evaluation_graph = build_evaluation_graph()


async def run_evaluation_pipeline(payload: EvaluationRequest) -> EvaluationResponse:
    """Entry point executing the LangGraph pipeline against an evaluation request."""
    start_time = time.perf_counter()

    initial_state: EvaluationState = {
        "submission_id": payload.submission_id,
        "student_text": payload.student_text,
        "image_base64": payload.image_base64,
        "task_prompt": payload.task_prompt,
        "level": payload.level,
        "text_type": payload.text_type,
        "correction_mode": payload.correction_mode,
        "min_words": payload.min_words,
        "max_words": payload.max_words,
        "retry_count": 0,
        "errors": [],
    }

    logger.info(
        "Starting LangGraph evaluation pipeline for submission %s (%s - %s, mode=%s, has_image=%s)",
        payload.submission_id,
        payload.level,
        payload.text_type,
        payload.correction_mode,
        bool(payload.image_base64),
    )

    final_state: EvaluationState = await evaluation_graph.ainvoke(initial_state)

    execution_duration = round(time.perf_counter() - start_time, 2)

    # Format output mistakes
    mistakes = [
        MistakeAnnotation.model_validate(m) for m in final_state.get("mistakes", [])
    ]
    praise_highlights = [str(p) for p in final_state.get("praise_highlights", [])]
    ai_det = AIDetectionResult.model_validate(final_state.get("ai_detection", {}))
    rubric_eval = RubricEvaluation.model_validate(
        final_state.get("rubric_evaluation", {})
    )
    feedback = PedagogicalFeedback.model_validate(final_state.get("feedback", {}))

    # Calculate token usage
    prompt_content = f"{payload.task_prompt} {final_state.get('sanitized_text', payload.student_text)}"
    completion_components = [
        final_state.get("exemplar_model", ""),
        feedback.overall_feedback,
        " ".join(feedback.strengths),
        " ".join(feedback.areas_for_improvement),
        " ".join(feedback.actionable_tips),
        ai_det.rationale,
    ]
    for m in mistakes:
        completion_components.append(f"{m.correction} {m.explanation}")

    measured_tokens = TokenCounter.measure_evaluation_tokens(
        prompt_text=prompt_content,
        generated_texts=completion_components,
        model_name=settings.LLM_MODEL_NAME,
    )
    token_metrics = TokenUsageMetrics(
        prompt_tokens=int(measured_tokens["prompt_tokens"]),
        completion_tokens=int(measured_tokens["completion_tokens"]),
        total_tokens=int(measured_tokens["total_tokens"]),
        estimated_cost_usd=float(measured_tokens["estimated_cost_usd"]),
        model_name=str(measured_tokens["model_name"]),
    )

    return EvaluationResponse(
        submission_id=final_state.get("submission_id", payload.submission_id),
        word_count=final_state.get("word_count", 0),
        mistakes=mistakes,
        praise_highlights=praise_highlights,
        correction_mode=payload.correction_mode,
        exemplar_model=final_state.get("exemplar_model", ""),
        rubric_evaluation=rubric_eval,
        feedback=feedback,
        ai_detection=ai_det,
        ocr_applied=final_state.get("ocr_applied", False),
        extracted_text=final_state.get("extracted_text"),
        zdr_enforced=final_state.get("zdr_enforced", True),
        sanitized_pii_count=final_state.get("sanitized_pii_count", 0),
        pii_types_detected=final_state.get("pii_types_detected", []),
        token_usage=token_metrics,
        status="SUCCESS",
        execution_time_seconds=execution_duration,
    )
