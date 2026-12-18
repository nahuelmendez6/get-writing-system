from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class MistakeAnnotation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., description="Unique mistake identifier")
    start_index: int = Field(
        ...,
        ge=0,
        description="Character start offset in the original text",
    )
    end_index: int = Field(
        ...,
        ge=0,
        description="Character end offset in the original text",
    )
    quote: str = Field(..., description="Original excerpt containing the mistake")
    correction: str = Field(..., description="Suggested correction")
    category: Literal["grammar", "spelling", "punctuation", "vocabulary", "style"] = (
        Field(..., description="Pedagogical category of the mistake")
    )
    code: str | None = Field(
        default=None,
        description="Departmental correction code (e.g. [WW], [WT], [SP], [INF], (Spanglish))",
    )
    explanation: str = Field(
        ...,
        description="Pedagogical explanation in British English explaining why it is an error",
    )


class AIDetectionResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    probability: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Estimated probability of synthetic AI generation",
    )
    is_likely_ai: bool = Field(
        ...,
        description="Alert flag indicating probable AI generation",
    )
    confidence: Literal["LOW", "MEDIUM", "HIGH"] = Field(
        ...,
        description="Confidence band of the detection assessment",
    )
    rationale: str = Field(
        ...,
        description="Detailed justification of stylistic and syntactic indicators",
    )


class CriterionEvaluation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str = Field(
        ...,
        description="Assessment criterion (Content, Communicative Achievement, Organisation, Language)",
    )
    score: float = Field(
        ...,
        ge=0.0,
        le=5.0,
        description="Assigned band score from 0.0 to 5.0",
    )
    max_score: float = Field(
        default=5.0,
        ge=1.0,
        description="Maximum attainable band score",
    )
    band_descriptor: str = Field(
        ...,
        description="Official descriptor matching the assigned band",
    )
    justification: str = Field(
        ...,
        description="Detailed pedagogical justification citing textual evidence",
    )


class RubricEvaluation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    criteria: list[CriterionEvaluation] = Field(
        ...,
        description="Evaluation across the 4 Cambridge criteria",
    )
    raw_score: float = Field(
        ...,
        ge=0.0,
        le=20.0,
        description="Total raw score sum across criteria (0 to 20)",
    )
    max_raw_score: float = Field(
        default=20.0,
        description="Maximum raw score possible",
    )
    institutional_score: float = Field(
        ...,
        ge=0.0,
        le=10.0,
        description="Calculated internal grade mapped to a 0.0 - 10.0 scale",
    )
    length_penalty: bool = Field(
        default=False,
        description="Flag indicating if length penalty was applied",
    )
    word_count_status: Literal["NORMAL", "TOO_SHORT", "TOO_LONG"] = Field(
        default="NORMAL",
        description="Assessment of word length relative to required bounds",
    )


class PedagogicalFeedback(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    overall_feedback: str = Field(
        ...,
        description="Overall qualitative assessment summary in British English",
    )
    strengths: list[str] = Field(
        ...,
        description="Key strengths observed in the writing (Top Bread, 2 to 4 points)",
    )
    areas_for_improvement: list[str] = Field(
        ...,
        description="Priority areas requiring correction and practice (The Filling, 2 to 4 points)",
    )
    actionable_tips: list[str] = Field(
        ...,
        description="Actionable tips for future writing assignments (Bottom Bread, exactly 3 items)",
    )
    c1_level_up_goal: str | None = Field(
        default=None,
        description="Specific level-up goal for Cambridge C1 / B2 progression",
    )
    checklist_audit: dict[str, Any] = Field(
        default_factory=dict,
        description="Audit verification against FCE/CAE parameters",
    )
    suggested_rewrites: list[dict[str, str]] = Field(
        default_factory=list,
        description="Model rewrites for clumsy/broken student sentences",
    )


class TokenUsageMetrics(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    prompt_tokens: int = Field(
        ...,
        ge=0,
        description="Number of prompt/input tokens processed",
    )
    completion_tokens: int = Field(
        ...,
        ge=0,
        description="Number of completion/output tokens generated",
    )
    total_tokens: int = Field(
        ...,
        ge=0,
        description="Total tokens (prompt + completion)",
    )
    estimated_cost_usd: float = Field(
        ...,
        ge=0.0,
        description="Estimated monetary cost in USD based on model rate card",
    )
    model_name: str = Field(
        ...,
        description="LLM model identifier used for estimation and execution",
    )


class EvaluationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    submission_id: str = Field(..., description="Submission identifier")
    word_count: int = Field(
        ...,
        ge=0,
        description="Total words counted in the student submission",
    )
    mistakes: list[MistakeAnnotation] = Field(
        default_factory=list,
        description="List of identified errors with character offsets and departmental codes",
    )
    praise_highlights: list[str] = Field(
        default_factory=list,
        description="Target grammar or vocabulary highlights worthy of praise (✓)",
    )
    correction_mode: str | None = Field(
        default=None,
        description="Calibrated prompt mode applied",
    )
    exemplar_model: str = Field(
        ...,
        description="Band 5 exemplary rewritten version of the text",
    )
    rubric_evaluation: RubricEvaluation = Field(
        ...,
        description="Detailed Cambridge rubric bands evaluation and institutional grade",
    )
    feedback: PedagogicalFeedback = Field(
        ...,
        description="Pedagogical feedback including strengths, improvements and actionable tips",
    )
    ai_detection: AIDetectionResult = Field(
        ...,
        description="AI text authorship evaluation result",
    )
    ocr_applied: bool = Field(
        default=False,
        description="Whether multimodal OCR transcription was executed on an image",
    )
    extracted_text: str | None = Field(
        default=None,
        description="Literal transcribed text if an image submission was provided",
    )
    zdr_enforced: bool = Field(
        default=True,
        description="Whether Zero Data Retention (ZDR) was enforced for external LLM calls",
    )
    sanitized_pii_count: int = Field(
        default=0,
        ge=0,
        description="Total number of sensitive PII occurrences redacted before evaluation",
    )
    pii_types_detected: list[str] = Field(
        default_factory=list,
        description="Categories of PII detected and redacted (e.g. EMAIL, PHONE, ID, STUDENT_NAME)",
    )
    token_usage: TokenUsageMetrics = Field(
        default_factory=lambda: TokenUsageMetrics(
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            estimated_cost_usd=0.0,
            model_name="mock",
        ),
        description="Token consumption measurement and estimated USD cost",
    )
    status: Literal["SUCCESS", "FAILED"] = Field(
        default="SUCCESS",
        description="Overall pipeline execution status",
    )
    execution_time_seconds: float = Field(
        ...,
        ge=0.0,
        description="Total execution time in seconds",
    )
