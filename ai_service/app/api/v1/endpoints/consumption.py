from fastapi import APIRouter, status

from app.core.token_counter import TokenCounter
from app.schemas.consumption import TokenEstimateRequest, TokenEstimateResponse

router = APIRouter()


@router.post(
    "/estimate",
    response_model=TokenEstimateResponse,
    status_code=status.HTTP_200_OK,
    summary="Estimate token consumption and cost for a prompt",
)
async def estimate_tokens(
    request: TokenEstimateRequest,
) -> TokenEstimateResponse:
    """Calculates approximate input tokens, expected output tokens, and USD cost."""
    prompt_tokens = TokenCounter.count_tokens(request.prompt_text)
    rate_card = TokenCounter.get_rate_card(request.model_name)
    cost = TokenCounter.calculate_cost_usd(
        prompt_tokens=prompt_tokens,
        completion_tokens=request.expected_output_tokens,
        model_name=request.model_name,
    )

    return TokenEstimateResponse(
        prompt_tokens=prompt_tokens,
        expected_completion_tokens=request.expected_output_tokens,
        total_tokens=prompt_tokens + request.expected_output_tokens,
        estimated_cost_usd=cost,
        model_name=request.model_name,
        input_rate_per_million=rate_card.input_cost_per_million,
        output_rate_per_million=rate_card.output_cost_per_million,
    )
