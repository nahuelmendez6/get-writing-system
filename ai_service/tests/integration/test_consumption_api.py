import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_estimate_tokens_endpoint(async_client: AsyncClient) -> None:
    """Test POST /api/v1/consumption/estimate."""
    payload = {
        "prompt_text": "Write a proposal to improve the local library facilities for teenagers.",
        "model_name": "gpt-4o",
        "expected_output_tokens": 500,
    }
    response = await async_client.post(
        "/internal/v1/consumption/estimate", json=payload
    )
    assert response.status_code == 200
    data = response.json()
    assert data["prompt_tokens"] > 0
    assert data["expected_completion_tokens"] == 500
    assert data["total_tokens"] == data["prompt_tokens"] + 500
    assert data["estimated_cost_usd"] > 0.0
    assert data["model_name"] == "gpt-4o"
    assert data["input_rate_per_million"] == 2.50
    assert data["output_rate_per_million"] == 10.00


@pytest.mark.asyncio
async def test_evaluate_pipeline_includes_token_usage(
    async_client: AsyncClient,
) -> None:
    """Test POST /api/v1/evaluate includes populated TokenUsageMetrics."""
    payload = {
        "submission_id": "test-sub-consumption-1",
        "student_text": (
            "Nowadays, technology is everywhere and people is using computers "
            "all the day. In this essay I will explain why this is important."
        ),
        "task_prompt": "Discuss the advantages and disadvantages of modern technology.",
        "level": "B2",
        "text_type": "essay",
        "min_words": 140,
        "max_words": 190,
    }
    response = await async_client.post("/internal/v1/evaluate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "token_usage" in data
    usage = data["token_usage"]
    assert usage["prompt_tokens"] > 0
    assert usage["completion_tokens"] > 0
    assert usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]
    assert usage["model_name"] is not None
