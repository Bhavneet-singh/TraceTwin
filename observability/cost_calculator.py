"""
Token cost estimation for LLM calls.

Prices are approximate and used for observability dashboards only.
Update MODEL_PRICING when provider rates change.
"""

from __future__ import annotations

# USD per 1M tokens (input, output)
MODEL_PRICING: dict[str, tuple[float, float]] = {
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4-turbo": (10.00, 30.00),
    "gpt-3.5-turbo": (0.50, 1.50),
    "mock-llm-v1": (0.0, 0.0),
    "mock-llm-v2": (0.0, 0.0),
}

# Context window sizes for usage percentage calculation
MODEL_CONTEXT_WINDOWS: dict[str, int] = {
    "gpt-4o": 128_000,
    "gpt-4o-mini": 128_000,
    "gpt-4-turbo": 128_000,
    "gpt-3.5-turbo": 16_385,
    "mock-llm-v1": 8_192,
    "mock-llm-v2": 16_384,
}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimate request cost in USD based on token counts."""
    pricing = MODEL_PRICING.get(model, (1.0, 3.0))  # conservative fallback
    input_cost = (input_tokens / 1_000_000) * pricing[0]
    output_cost = (output_tokens / 1_000_000) * pricing[1]
    return input_cost + output_cost


def context_window_usage_pct(model: str, total_tokens: int) -> float:
    """Calculate percentage of context window consumed."""
    window = MODEL_CONTEXT_WINDOWS.get(model, 8_192)
    return min(100.0, (total_tokens / window) * 100)
