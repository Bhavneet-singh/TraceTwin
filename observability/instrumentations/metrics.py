"""
Custom OpenTelemetry metrics for AI agent observability.

These metrics power SigNoz dashboards for:
- Token usage and cost trends
- Per-step latency breakdown
- Success/error rates
- Model version comparisons
"""

from __future__ import annotations

from opentelemetry.metrics import Counter, Histogram, Meter, UpDownCounter


class AgentMetrics:
    """Production-grade custom metrics for TraceTwin agent runs."""

    def __init__(self, meter: Meter) -> None:
        # Token counters — dimensions: model, step_type, run_version
        self.tokens_input: Counter = meter.create_counter(
            name="tracetwin.tokens.input",
            description="Total input tokens consumed by LLM calls",
            unit="token",
        )
        self.tokens_output: Counter = meter.create_counter(
            name="tracetwin.tokens.output",
            description="Total output tokens produced by LLM calls",
            unit="token",
        )

        # Cost tracking
        self.estimated_cost: Counter = meter.create_counter(
            name="tracetwin.cost.estimated_usd",
            description="Estimated LLM cost in USD",
            unit="USD",
        )

        # Latency histograms per step type
        self.step_latency: Histogram = meter.create_histogram(
            name="tracetwin.step.latency",
            description="Latency per agent step in milliseconds",
            unit="ms",
        )

        self.llm_latency: Histogram = meter.create_histogram(
            name="tracetwin.llm.latency",
            description="LLM call latency in milliseconds",
            unit="ms",
        )

        self.tool_latency: Histogram = meter.create_histogram(
            name="tracetwin.tool.latency",
            description="Tool execution latency in milliseconds",
            unit="ms",
        )

        # Success / failure counters
        self.agent_runs: Counter = meter.create_counter(
            name="tracetwin.agent.runs",
            description="Total agent run attempts",
        )
        self.agent_errors: Counter = meter.create_counter(
            name="tracetwin.agent.errors",
            description="Agent run failures by error category",
        )
        self.tool_invocations: Counter = meter.create_counter(
            name="tracetwin.tool.invocations",
            description="Tool invocation count",
        )
        self.tool_failures: Counter = meter.create_counter(
            name="tracetwin.tool.failures",
            description="Tool execution failures",
        )

        # Context window gauge-like counter (track max usage per run)
        self.context_window_usage: UpDownCounter = meter.create_up_down_counter(
            name="tracetwin.context.window.tokens",
            description="Context window tokens in use",
            unit="token",
        )

        # Decision quality metric
        self.decisions: Counter = meter.create_counter(
            name="tracetwin.decisions",
            description="Agent routing/decision outcomes",
        )

    def record_llm_usage(
        self,
        *,
        model: str,
        step_type: str,
        run_version: str,
        input_tokens: int,
        output_tokens: int,
        cost_usd: float,
        latency_ms: float,
    ) -> None:
        labels = {"model": model, "step_type": step_type, "run_version": run_version}
        self.tokens_input.add(input_tokens, labels)
        self.tokens_output.add(output_tokens, labels)
        self.estimated_cost.add(cost_usd, labels)
        self.llm_latency.record(latency_ms, labels)

    def record_tool_call(
        self,
        *,
        tool_name: str,
        success: bool,
        latency_ms: float,
        run_version: str,
    ) -> None:
        labels = {"tool_name": tool_name, "run_version": run_version}
        self.tool_invocations.add(1, labels)
        self.tool_latency.record(latency_ms, labels)
        if not success:
            self.tool_failures.add(1, labels)

    def record_agent_run(self, *, run_version: str, success: bool, error_category: str = "") -> None:
        labels = {"run_version": run_version, "status": "success" if success else "error"}
        self.agent_runs.add(1, labels)
        if not success:
            self.agent_errors.add(1, {**labels, "error_category": error_category})

    def record_step(self, *, step_type: str, latency_ms: float, run_version: str) -> None:
        self.step_latency.record(latency_ms, {"step_type": step_type, "run_version": run_version})

    def record_decision(self, *, decision: str, run_version: str) -> None:
        self.decisions.add(1, {"decision": decision, "run_version": run_version})
