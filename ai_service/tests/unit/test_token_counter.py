import pytest

from app.core.token_counter import TokenCounter


def test_token_counter_empty_and_whitespace() -> None:
    """Test counting on empty string and spaces."""
    assert TokenCounter.count_tokens("") == 0
    assert TokenCounter.count_tokens("   ") >= 1


def test_token_counter_standard_text() -> None:
    """Test token counter on typical student essay sentences."""
    sentence = "In conclusion, modern technology has significantly transformed education."
    tokens = TokenCounter.count_tokens(sentence)
    # 9 words + punctuation, typical BPE is ~11-14 tokens
    assert 9 <= tokens <= 18


def test_get_rate_card_exact_and_fuzzy() -> None:
    """Test rate card lookup for official models and fallbacks."""
    gpt4o = TokenCounter.get_rate_card("gpt-4o")
    assert gpt4o.input_cost_per_million == 2.50
    assert gpt4o.output_cost_per_million == 10.00

    claude = TokenCounter.get_rate_card("claude-3-5-sonnet-20240620")
    assert claude.input_cost_per_million == 3.00
    assert claude.output_cost_per_million == 15.00

    gemini = TokenCounter.get_rate_card("gemini-1.5-pro-preview")
    assert gemini.input_cost_per_million == 1.25

    mock = TokenCounter.get_rate_card("mock")
    assert mock.input_cost_per_million == 0.0

    unknown = TokenCounter.get_rate_card("unknown-model-xyz")
    assert unknown.input_cost_per_million == 2.50  # Default


def test_calculate_cost_usd() -> None:
    """Test cost calculation with gpt-4o rates."""
    # 10,000 in ($0.025) + 5,000 out ($0.05) = $0.075
    cost = TokenCounter.calculate_cost_usd(10_000, 5_000, "gpt-4o")
    assert cost == pytest.approx(0.075, rel=1e-3)


def test_measure_evaluation_tokens() -> None:
    """Test full evaluation measurement with prompt and completion components."""
    prompt = "Write an essay about technology in education for Cambridge C1."
    completions = [
        "Technology has redefined classroom learning...",
        "Strength 1: excellent cohesion.",
        "Tip 1: vary advanced vocabulary.",
    ]
    measured = TokenCounter.measure_evaluation_tokens(
        prompt_text=prompt,
        generated_texts=completions,
        model_name="gpt-4o",
    )
    assert measured["prompt_tokens"] > 0
    assert measured["completion_tokens"] > 0
    assert measured["total_tokens"] == (
        measured["prompt_tokens"] + measured["completion_tokens"]
    )
    assert measured["estimated_cost_usd"] > 0.0
    assert measured["model_name"] == "gpt-4o"
