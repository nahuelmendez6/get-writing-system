import math
import re
from dataclasses import dataclass
from typing import Final

from app.core.logging import logger


@dataclass(frozen=True)
class ModelRateCard:
    """Pricing rates per 1,000,000 tokens in USD."""

    input_cost_per_million: float
    output_cost_per_million: float


# Official provider pricing per 1M tokens (USD)
MODEL_RATE_CARDS: Final[dict[str, ModelRateCard]] = {
    "gpt-4o": ModelRateCard(
        input_cost_per_million=2.50, output_cost_per_million=10.00
    ),
    "gpt-4o-2024-08-06": ModelRateCard(
        input_cost_per_million=2.50, output_cost_per_million=10.00
    ),
    "gpt-4o-mini": ModelRateCard(
        input_cost_per_million=0.15, output_cost_per_million=0.60
    ),
    "claude-3-5-sonnet": ModelRateCard(
        input_cost_per_million=3.00, output_cost_per_million=15.00
    ),
    "claude-3-haiku": ModelRateCard(
        input_cost_per_million=0.25, output_cost_per_million=1.25
    ),
    "gemini-1.5-pro": ModelRateCard(
        input_cost_per_million=1.25, output_cost_per_million=5.00
    ),
    "gemini-1.5-flash": ModelRateCard(
        input_cost_per_million=0.075, output_cost_per_million=0.30
    ),
    "gemini-3.1-flash-lite": ModelRateCard(
        input_cost_per_million=0.075, output_cost_per_million=0.30
    ),
    "gemini-3.5-flash-lite": ModelRateCard(
        input_cost_per_million=0.075, output_cost_per_million=0.30
    ),
    "gemini-3-flash-preview": ModelRateCard(
        input_cost_per_million=0.10, output_cost_per_million=0.40
    ),
    "gemini-3.5-flash": ModelRateCard(
        input_cost_per_million=0.075, output_cost_per_million=0.30
    ),
    "mock": ModelRateCard(input_cost_per_million=0.0, output_cost_per_million=0.0),
}

DEFAULT_RATE_CARD: Final[ModelRateCard] = ModelRateCard(
    input_cost_per_million=2.50, output_cost_per_million=10.00
)

# Conservative USD -> EUR reference exchange rate for BE-14 cost observability
USD_TO_EUR_RATE: Final[float] = 0.92

# Regex pattern splitting text into subword candidates, matching BPE tokenization
_TOKEN_PATTERN = re.compile(
    r"""'s|'t|'re|'ve|'m|'ll|'d|\s?[a-zA-Z]+|\s?\d+|[^\w\s]|\s+"""
)


class TokenCounter:
    """High-precision token estimation and cost calculation engine for LLM interactions."""

    @staticmethod
    def count_tokens(text: str) -> int:
        """Count approximate BPE tokens in a string.

        Uses regex chunking calibrated against standard OpenAI cl100k / o200k tokenizers.
        Guarantees non-negative integer count.
        """
        if not text:
            return 0

        tokens = _TOKEN_PATTERN.findall(text)
        count = 0
        for token in tokens:
            stripped = token.strip()
            if not stripped:
                count += max(1, math.ceil(len(token) / 4))
            elif len(stripped) > 9:
                count += math.ceil(len(stripped) / 5.0)
            else:
                count += 1

        return max(1, count)

    @staticmethod
    def get_rate_card(model_name: str) -> ModelRateCard:
        """Retrieve the pricing rate card for the given model or return the default card."""
        normalized_name = model_name.strip().lower()
        if normalized_name in MODEL_RATE_CARDS:
            return MODEL_RATE_CARDS[normalized_name]

        # Fuzzy match prefix
        for key, card in MODEL_RATE_CARDS.items():
            if key in normalized_name:
                return card

        return DEFAULT_RATE_CARD

    @classmethod
    def calculate_cost_usd(
        cls,
        prompt_tokens: int,
        completion_tokens: int,
        model_name: str,
    ) -> float:
        """Calculate estimated total cost in USD for the given token volume and model."""
        card = cls.get_rate_card(model_name)
        input_cost = (prompt_tokens / 1_000_000.0) * card.input_cost_per_million
        output_cost = (completion_tokens / 1_000_000.0) * card.output_cost_per_million
        total = round(input_cost + output_cost, 6)
        logger.debug(
            "Cost calculation: %d prompt tokens + %d completion tokens on '%s' -> $%.6f",
            prompt_tokens,
            completion_tokens,
            model_name,
            total,
        )
        return total

    @classmethod
    def usd_to_eur(
        cls,
        cost_usd: float,
        usd_to_eur_rate: float = USD_TO_EUR_RATE,
    ) -> float:
        """Convert a USD monetary estimate to EUR rounded to 6 decimal places."""
        return round(max(0.0, cost_usd) * usd_to_eur_rate, 6)

    @classmethod
    def calculate_cost_eur(
        cls,
        prompt_tokens: int,
        completion_tokens: int,
        model_name: str,
        usd_to_eur_rate: float = USD_TO_EUR_RATE,
    ) -> float:
        """Calculate estimated total cost in EUR for the given token volume and model."""
        cost_usd = cls.calculate_cost_usd(prompt_tokens, completion_tokens, model_name)
        return cls.usd_to_eur(cost_usd, usd_to_eur_rate=usd_to_eur_rate)

    @classmethod
    def measure_evaluation_tokens(
        cls,
        prompt_text: str,
        generated_texts: list[str],
        model_name: str,
    ) -> dict[str, float | int | str]:
        """Measure full evaluation tokens from prompt input and generated components."""
        prompt_tokens = cls.count_tokens(prompt_text)
        completion_tokens = sum(cls.count_tokens(t) for t in generated_texts)
        total_tokens = prompt_tokens + completion_tokens
        cost_usd = cls.calculate_cost_usd(prompt_tokens, completion_tokens, model_name)

        return {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "estimated_cost_usd": cost_usd,
            "model_name": model_name,
        }
