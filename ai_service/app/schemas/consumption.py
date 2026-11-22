from pydantic import BaseModel, ConfigDict, Field


class TokenEstimateRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    prompt_text: str = Field(..., min_length=1, description="Input text to measure")
    model_name: str = Field(
        default="gpt-4o",
        description="Target LLM model (e.g. gpt-4o, gpt-4o-mini, claude-3-5-sonnet)",
    )
    expected_output_tokens: int = Field(
        default=400,
        ge=0,
        description="Anticipated output tokens for cost estimation",
    )


class TokenEstimateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    prompt_tokens: int = Field(..., ge=0, description="Estimated prompt tokens")
    expected_completion_tokens: int = Field(
        ...,
        ge=0,
        description="Anticipated completion tokens",
    )
    total_tokens: int = Field(..., ge=0, description="Total expected tokens")
    estimated_cost_usd: float = Field(
        ...,
        ge=0.0,
        description="Estimated monetary cost in USD",
    )
    model_name: str = Field(..., description="Evaluated model name")
    input_rate_per_million: float = Field(..., ge=0.0)
    output_rate_per_million: float = Field(..., ge=0.0)
