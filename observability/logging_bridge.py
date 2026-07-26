"""
Structured logging bridge — emits correlated logs visible in SigNoz.

Logs include trace_id and span_id for jump-from-trace-to-log navigation.
"""

from __future__ import annotations

import logging
from typing import Any

from opentelemetry import trace


def get_trace_context() -> dict[str, str]:
    """Extract current trace/span IDs for log correlation."""
    span = trace.get_current_span()
    ctx = span.get_span_context()
    if ctx.is_valid:
        return {
            "trace_id": format(ctx.trace_id, "032x"),
            "span_id": format(ctx.span_id, "016x"),
        }
    return {}


class TraceCorrelatedLogger:
    """Wrapper that injects trace context into log records."""

    def __init__(self, name: str) -> None:
        self._logger = logging.getLogger(name)

    def _enrich(self, extra: dict[str, Any] | None) -> dict[str, Any]:
        merged = dict(get_trace_context())
        if extra:
            merged.update(extra)
        return merged

    def info(self, msg: str, **kwargs: Any) -> None:
        self._logger.info(msg, extra=self._enrich(kwargs))

    def warning(self, msg: str, **kwargs: Any) -> None:
        self._logger.warning(msg, extra=self._enrich(kwargs))

    def error(self, msg: str, **kwargs: Any) -> None:
        self._logger.error(msg, extra=self._enrich(kwargs))

    def debug(self, msg: str, **kwargs: Any) -> None:
        self._logger.debug(msg, extra=self._enrich(kwargs))
