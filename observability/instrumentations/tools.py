"""
Tool invocation instrumentation.

Creates spans following gen_ai.tool.* conventions plus TraceTwin extensions
for success tracking, latency, and argument metadata.
"""

from __future__ import annotations

import json
import logging
import time
from contextlib import contextmanager
from typing import Any, Generator

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from observability.attributes import TraceTwinAttributes, tool_span_name
from observability.setup import get_agent_metrics

_logger = logging.getLogger(__name__)
_tracer = trace.get_tracer("tracetwin.tools", "1.0.0")


@contextmanager
def trace_tool_call(
    *,
    tool_name: str,
    tool_type: str = "function",
    run_id: str,
    run_version: str,
    step_index: int,
    arguments: dict[str, Any] | None = None,
) -> Generator[dict[str, Any], None, None]:
    """
    Wrap a tool execution with an OpenTelemetry span.

    The span includes tool name, type, arguments (sanitized), and outcome.
    """
    span_name = tool_span_name(tool_name)
    start = time.perf_counter()
    span_ctx: dict[str, Any] = {"success": True}

    with _tracer.start_as_current_span(span_name) as span:
        span.set_attributes(
            {
                TraceTwinAttributes.GEN_AI_TOOL_NAME: tool_name,
                TraceTwinAttributes.GEN_AI_TOOL_TYPE: tool_type,
                TraceTwinAttributes.TT_STEP_TYPE: "tool_call",
                TraceTwinAttributes.TT_STEP_INDEX: step_index,
                TraceTwinAttributes.TT_RUN_ID: run_id,
                TraceTwinAttributes.TT_RUN_VERSION: run_version,
                TraceTwinAttributes.GEN_AI_OPERATION: "execute_tool",
            }
        )

        if arguments:
            # Sanitize and truncate arguments for span attributes
            safe_args = {k: str(v)[:200] for k, v in arguments.items()}
            span.set_attribute("gen_ai.tool.arguments", json.dumps(safe_args))

        span.add_event("tool.execution.started", {"tool_name": tool_name})

        try:
            yield span_ctx
        except Exception as exc:
            span_ctx["success"] = False
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            span.set_attribute(TraceTwinAttributes.TT_ERROR_CATEGORY, type(exc).__name__)
            span.record_exception(exc)
            _logger.exception("Tool execution failed", extra={"tool": tool_name, "run_id": run_id})
            raise
        finally:
            latency_ms = (time.perf_counter() - start) * 1000
            success = span_ctx.get("success", True)
            result_preview = span_ctx.get("result_preview", "")

            span.set_attributes(
                {
                    TraceTwinAttributes.TT_TOOL_SUCCESS: success,
                    TraceTwinAttributes.TT_TOOL_LATENCY_MS: round(latency_ms, 2),
                }
            )

            if result_preview:
                span.set_attribute("tracetwin.tool.result_preview", result_preview[:300])

            span.add_event(
                "tool.execution.completed",
                {"success": success, "latency_ms": round(latency_ms, 2)},
            )

            try:
                metrics = get_agent_metrics()
                metrics.record_tool_call(
                    tool_name=tool_name,
                    success=success,
                    latency_ms=latency_ms,
                    run_version=run_version,
                )
                metrics.record_step(
                    step_type="tool_call",
                    latency_ms=latency_ms,
                    run_version=run_version,
                )
            except RuntimeError:
                pass
