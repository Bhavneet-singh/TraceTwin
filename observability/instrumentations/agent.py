"""
Top-level agent workflow instrumentation.

Creates the root span for each agent run with gen_ai.agent.* attributes
and orchestrates child spans for planning, execution, and evaluation.
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import contextmanager
from typing import Any, Generator

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from observability.attributes import TraceTwinAttributes, agent_span_name
from observability.setup import get_agent_metrics

_logger = logging.getLogger(__name__)
_tracer = trace.get_tracer("tracetwin.agent", "1.0.0")

AGENT_NAME = "tracetwin-research-agent"


@contextmanager
def trace_agent_run(
    *,
    query: str,
    run_version: str = "v1",
    conversation_id: str | None = None,
) -> Generator[dict[str, Any], None, None]:
    """
    Root span for a complete agent execution.

    All child spans (LLM, tools, memory) nest under this span,
    enabling end-to-end trace visualization in SigNoz.
    """
    run_id = str(uuid.uuid4())
    conversation_id = conversation_id or str(uuid.uuid4())
    span_name = agent_span_name(AGENT_NAME, "research")
    start = time.perf_counter()
    run_ctx: dict[str, Any] = {
        "run_id": run_id,
        "conversation_id": conversation_id,
        "step_index": 0,
    }

    with _tracer.start_as_current_span(span_name) as span:
        span.set_attributes(
            {
                TraceTwinAttributes.GEN_AI_AGENT_NAME: AGENT_NAME,
                TraceTwinAttributes.GEN_AI_AGENT_ID: AGENT_NAME,
                TraceTwinAttributes.GEN_AI_CONVERSATION_ID: conversation_id,
                TraceTwinAttributes.GEN_AI_OPERATION: "invoke_agent",
                TraceTwinAttributes.TT_RUN_ID: run_id,
                TraceTwinAttributes.TT_RUN_VERSION: run_version,
                TraceTwinAttributes.TT_QUERY: query[:500],
            }
        )
        span.add_event("agent.run.started", {"query": query[:200]})

        _logger.info(
            "Agent run started",
            extra={"run_id": run_id, "run_version": run_version, "query": query[:100]},
        )

        error_category = ""
        success = True

        try:
            yield run_ctx
        except Exception as exc:
            success = False
            error_category = type(exc).__name__
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            span.set_attribute(TraceTwinAttributes.TT_ERROR_CATEGORY, error_category)
            span.record_exception(exc)
            _logger.exception("Agent run failed", extra={"run_id": run_id})
            raise
        finally:
            latency_ms = (time.perf_counter() - start) * 1000
            total_cost = run_ctx.get("total_cost_usd", 0.0)
            total_tokens = run_ctx.get("total_tokens", 0)
            steps_completed = run_ctx.get("step_index", 0)

            span.set_attributes(
                {
                    "tracetwin.run.total_cost_usd": round(total_cost, 6),
                    "tracetwin.run.total_tokens": total_tokens,
                    "tracetwin.run.steps_completed": steps_completed,
                    "tracetwin.run.latency_ms": round(latency_ms, 2),
                    "tracetwin.run.success": success,
                }
            )
            span.add_event(
                "agent.run.completed",
                {
                    "success": success,
                    "latency_ms": round(latency_ms, 2),
                    "total_cost_usd": round(total_cost, 6),
                    "steps": steps_completed,
                },
            )

            try:
                metrics = get_agent_metrics()
                metrics.record_agent_run(
                    run_version=run_version,
                    success=success,
                    error_category=error_category,
                )
            except RuntimeError:
                pass


@contextmanager
def trace_agent_step(
    *,
    step_name: str,
    step_type: str,
    run_ctx: dict[str, Any],
) -> Generator[None, None, None]:
    """Generic span for non-LLM/non-tool agent steps (routing, retry, etc.)."""
    run_ctx["step_index"] = run_ctx.get("step_index", 0) + 1
    step_index = run_ctx["step_index"]

    with _tracer.start_as_current_span(f"agent.step {step_name}") as span:
        span.set_attributes(
            {
                TraceTwinAttributes.TT_STEP_NAME: step_name,
                TraceTwinAttributes.TT_STEP_TYPE: step_type,
                TraceTwinAttributes.TT_STEP_INDEX: step_index,
                TraceTwinAttributes.TT_RUN_ID: run_ctx["run_id"],
                TraceTwinAttributes.TT_RUN_VERSION: run_ctx.get("run_version", "v1"),
            }
        )
        yield
