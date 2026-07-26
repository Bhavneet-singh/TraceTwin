"""
LLM call instrumentation with GenAI semantic conventions.

Every LLM invocation creates a child span with:
- Token usage attributes
- Cost estimation
- Context window utilization
- Model and provider metadata
"""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Generator

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from observability.attributes import (
    AgentStepType,
    GenAIOperation,
    TraceTwinAttributes,
    build_llm_attributes,
    llm_span_name,
)
from observability.cost_calculator import context_window_usage_pct, estimate_cost_usd
from observability.setup import get_agent_metrics

_logger = logging.getLogger(__name__)
_tracer = trace.get_tracer("tracetwin.llm", "1.0.0")


@dataclass
class LLMResult:
    """Structured LLM response for instrumentation."""

    content: str
    input_tokens: int
    output_tokens: int
    model: str
    finish_reason: str = "stop"
    latency_ms: float = 0.0


@contextmanager
def trace_llm_call(
    *,
    model: str,
    step_type: AgentStepType,
    step_index: int,
    run_id: str,
    run_version: str,
    prompt_version: str = "v1",
    temperature: float = 0.7,
    max_tokens: int = 2048,
    provider: str = "openai",
    operation: GenAIOperation = GenAIOperation.CHAT,
    capture_prompt: bool = False,
    prompt_preview: str | None = None,
) -> Generator[dict[str, Any], None, None]:
    """
    Context manager that wraps an LLM call with a rich OTel span.

    Usage:
        with trace_llm_call(model="gpt-4o-mini", ...) as span_ctx:
            result = call_llm(...)
            span_ctx["result"] = result
    """
    span_name = llm_span_name(operation, model)
    start = time.perf_counter()
    span_ctx: dict[str, Any] = {}

    with _tracer.start_as_current_span(span_name) as span:
        # Set initial attributes before the call
        initial_attrs = build_llm_attributes(
            model=model,
            provider=provider,
            operation=operation,
            temperature=temperature,
            max_tokens=max_tokens,
            run_id=run_id,
            run_version=run_version,
            step_type=step_type,
            step_index=step_index,
        )
        initial_attrs[TraceTwinAttributes.TT_PROMPT_VERSION] = prompt_version
        initial_attrs[TraceTwinAttributes.GEN_AI_AGENT_NAME] = "tracetwin-research-agent"

        if capture_prompt and prompt_preview:
            # Opt-in prompt capture — truncated for safety
            initial_attrs["gen_ai.prompt.preview"] = prompt_preview[:500]

        span.set_attributes(initial_attrs)
        span.add_event("llm.request.started", {"step_type": step_type.value})

        try:
            yield span_ctx
        except Exception as exc:
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            span.set_attribute(TraceTwinAttributes.TT_ERROR_CATEGORY, type(exc).__name__)
            span.record_exception(exc)
            _logger.exception("LLM call failed", extra={"run_id": run_id, "step": step_type.value})
            raise
        finally:
            latency_ms = (time.perf_counter() - start) * 1000
            result: LLMResult | None = span_ctx.get("result")

            if result:
                cost = estimate_cost_usd(result.model, result.input_tokens, result.output_tokens)
                ctx_pct = context_window_usage_pct(
                    result.model, result.input_tokens + result.output_tokens
                )

                span.set_attributes(
                    build_llm_attributes(
                        model=result.model,
                        provider=provider,
                        operation=operation,
                        input_tokens=result.input_tokens,
                        output_tokens=result.output_tokens,
                        finish_reason=result.finish_reason,
                        run_id=run_id,
                        run_version=run_version,
                        step_type=step_type,
                        step_index=step_index,
                        cost_usd=cost,
                        context_window_pct=ctx_pct,
                    )
                )
                span.add_event(
                    "llm.response.completed",
                    {
                        "input_tokens": result.input_tokens,
                        "output_tokens": result.output_tokens,
                        "cost_usd": round(cost, 6),
                        "latency_ms": round(latency_ms, 2),
                    },
                )

                # Record custom metrics
                try:
                    metrics = get_agent_metrics()
                    metrics.record_llm_usage(
                        model=result.model,
                        step_type=step_type.value,
                        run_version=run_version,
                        input_tokens=result.input_tokens,
                        output_tokens=result.output_tokens,
                        cost_usd=cost,
                        latency_ms=latency_ms,
                    )
                    metrics.record_step(
                        step_type=step_type.value,
                        latency_ms=latency_ms,
                        run_version=run_version,
                    )
                except RuntimeError:
                    pass  # Metrics not initialized (e.g., unit tests)

            span.set_attribute("tracetwin.latency_ms", round(latency_ms, 2))
