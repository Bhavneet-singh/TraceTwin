"""
TraceTwin Research Agent — multi-step AI agent with deep OpenTelemetry instrumentation.

Workflow:
  1. PLAN     — LLM decomposes the query into research sub-tasks
  2. SEARCH   — Web search tool gathers sources
  3. MEMORY   — Store/retrieve intermediate findings
  4. ANALYZE  — Document analyzer extracts key points
  5. SYNTHESIZE — LLM produces final answer
  6. EVALUATE — LLM self-evaluates quality and decides if retry is needed

Every step emits rich spans + custom metrics visible in SigNoz.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from agent.config import settings
from agent.tools.document_analyzer import analyze_documents
from agent.tools.memory_store import memory_read, memory_write
from agent.tools.web_search import web_search
from observability.attributes import AgentStepType, TraceTwinAttributes
from observability.cost_calculator import estimate_cost_usd
from observability.instrumentations.agent import trace_agent_run, trace_agent_step
from observability.instrumentations.llm import LLMResult, trace_llm_call
from observability.instrumentations.tools import trace_tool_call
from observability.logging_bridge import TraceCorrelatedLogger
from observability.setup import get_agent_metrics

logger = TraceCorrelatedLogger(__name__)


@dataclass
class AgentResponse:
    """Structured response from a research agent run."""

    answer: str
    run_id: str
    run_version: str
    steps_completed: int
    total_tokens: int
    total_cost_usd: float
    sources: list[str] = field(default_factory=list)
    confidence: float = 0.0
    trace_id: str = ""
    evaluation: dict[str, Any] = field(default_factory=dict)


class MockLLM:
    """
    Deterministic mock LLM for demo/hackathon runs without API keys.

    Simulates realistic token counts and latencies per step type.
    """

    RESPONSES: dict[str, str] = {
        "plan": json.dumps(
            {
                "sub_tasks": [
                    "Search for authoritative sources on the topic",
                    "Analyze and extract key findings",
                    "Cross-reference with prior knowledge in memory",
                    "Synthesize a comprehensive answer",
                ],
                "search_queries": ["{query} observability best practices", "{query} OpenTelemetry"],
                "estimated_steps": 4,
            }
        ),
        "synthesize": (
            "Based on my research, {query} requires comprehensive observability "
            "using OpenTelemetry semantic conventions. Key recommendations:\n\n"
            "1. **Full Trace Coverage**: Instrument every LLM call, tool invocation, "
            "and agent decision as nested spans.\n"
            "2. **Custom Metrics**: Track token usage, cost per request, and step latency.\n"
            "3. **Correlated Telemetry**: Link traces → logs → metrics in SigNoz.\n"
            "4. **Alerting**: Set thresholds for cost, latency, and error rates.\n\n"
            "Sources analyzed: {source_count} documents."
        ),
        "evaluate": json.dumps(
            {
                "quality_score": 0.87,
                "completeness": 0.9,
                "needs_retry": False,
                "reasoning": "Answer covers key aspects with sufficient source backing.",
            }
        ),
    }

    TOKEN_PROFILES: dict[str, tuple[int, int]] = {
        "plan": (450, 180),
        "synthesize": (800, 350),
        "evaluate": (600, 120),
    }

    def invoke(self, step: str, query: str = "", **kwargs: Any) -> LLMResult:
        time.sleep({"plan": 0.3, "synthesize": 0.5, "evaluate": 0.2}.get(step, 0.3))

        source_count = kwargs.get("source_count", 3)
        if step == "plan":
            content = json.dumps(
                {
                    "sub_tasks": [
                        "Search for authoritative sources on the topic",
                        "Analyze and extract key findings",
                        "Cross-reference with prior knowledge in memory",
                        "Synthesize a comprehensive answer",
                    ],
                    "search_queries": [f"{query} observability best practices", f"{query} OpenTelemetry"],
                    "estimated_steps": 4,
                }
            )
        elif step == "synthesize":
            content = (
                f"Based on my research, {query} requires comprehensive observability "
                "using OpenTelemetry semantic conventions. Key recommendations:\n\n"
                "1. **Full Trace Coverage**: Instrument every LLM call, tool invocation, "
                "and agent decision as nested spans.\n"
                "2. **Custom Metrics**: Track token usage, cost per request, and step latency.\n"
                "3. **Correlated Telemetry**: Link traces → logs → metrics in SigNoz.\n"
                "4. **Alerting**: Set thresholds for cost, latency, and error rates.\n\n"
                f"Sources analyzed: {source_count} documents."
            )
        elif step == "evaluate":
            content = json.dumps(
                {
                    "quality_score": 0.87,
                    "completeness": 0.9,
                    "needs_retry": False,
                    "reasoning": "Answer covers key aspects with sufficient source backing.",
                }
            )
        else:
            content = f"Mock response for {query}"

        input_t, output_t = self.TOKEN_PROFILES.get(step, (300, 150))
        model = kwargs.get("model", "mock-llm-v1")

        return LLMResult(
            content=content,
            input_tokens=input_t,
            output_tokens=output_t,
            model=model,
            finish_reason="stop",
        )


class ResearchAgent:
    """Multi-step research agent with production-grade observability."""

    def __init__(self) -> None:
        self._mock = MockLLM()
        self._real_llm = None

        if not settings.use_mock_llm:
            try:
                from langchain_openai import ChatOpenAI

                self._real_llm = ChatOpenAI(
                    api_key=settings.openai_api_key,
                    model=settings.agent_model,
                    temperature=settings.agent_temperature,
                    max_tokens=settings.agent_max_tokens,
                )
            except ImportError:
                logging.warning("langchain-openai not available, falling back to mock LLM")

    def _call_llm(
        self,
        step: str,
        prompt: str,
        model: str,
        step_type: AgentStepType,
        step_index: int,
        run_id: str,
        run_version: str,
        **kwargs: Any,
    ) -> LLMResult:
        """Execute an LLM call with full OTel instrumentation."""
        with trace_llm_call(
            model=model,
            step_type=step_type,
            step_index=step_index,
            run_id=run_id,
            run_version=run_version,
            temperature=settings.agent_temperature,
            max_tokens=settings.agent_max_tokens,
            capture_prompt=settings.tracetwin_capture_prompts,
            prompt_preview=prompt[:500] if settings.tracetwin_capture_prompts else None,
        ) as span_ctx:
            if settings.use_mock_llm or self._real_llm is None:
                result = self._mock.invoke(step, query=kwargs.get("query", ""), model=model)
            else:
                from langchain_core.messages import HumanMessage

                start = time.perf_counter()
                response = self._real_llm.invoke([HumanMessage(content=prompt)])
                latency = (time.perf_counter() - start) * 1000

                usage = getattr(response, "usage_metadata", None) or {}
                result = LLMResult(
                    content=response.content,
                    input_tokens=usage.get("input_tokens", len(prompt.split()) * 2),
                    output_tokens=usage.get("output_tokens", len(response.content.split()) * 2),
                    model=model,
                    latency_ms=latency,
                )

            span_ctx["result"] = result
            return result

    def run(self, query: str, run_version: str | None = None) -> AgentResponse:
        """
        Execute the full research workflow with end-to-end tracing.

        Returns structured response with cost/token metadata.
        """
        run_version = run_version or settings.tracetwin_run_version
        model = settings.model_for_version(run_version)
        total_tokens = 0
        total_cost = 0.0
        sources: list[str] = []

        with trace_agent_run(query=query, run_version=run_version) as run_ctx:
            run_ctx["run_version"] = run_version
            run_id = run_ctx["run_id"]

            # ── Step 1: Planning ──────────────────────────────────────────
            plan_result = self._call_llm(
                step="plan",
                prompt=f"Create a research plan for: {query}",
                model=model,
                step_type=AgentStepType.PLANNING,
                step_index=1,
                run_id=run_id,
                run_version=run_version,
                query=query,
            )
            plan = json.loads(plan_result.content)
            total_tokens += plan_result.input_tokens + plan_result.output_tokens
            total_cost += estimate_cost_usd(model, plan_result.input_tokens, plan_result.output_tokens)

            logger.info("Planning complete", run_id=run_id, sub_tasks=len(plan.get("sub_tasks", [])))

            # ── Step 2: Memory check ──────────────────────────────────────
            with trace_agent_step(step_name="memory_check", step_type="memory_read", run_ctx=run_ctx):
                with trace_tool_call(
                    tool_name="memory_read",
                    tool_type="retrieval",
                    run_id=run_id,
                    run_version=run_version,
                    step_index=run_ctx["step_index"],
                    arguments={"key": f"topic:{query[:30]}"},
                ) as tool_ctx:
                    mem_result = memory_read(f"topic:{query[:30]}")
                    tool_ctx["result_preview"] = str(mem_result)[:200]

            # ── Step 3: Web search ────────────────────────────────────────
            search_queries = plan.get("search_queries", [query])
            all_results: list[dict[str, str]] = []

            for sq in search_queries[:2]:
                formatted_query = sq.replace("{query}", query)
                with trace_tool_call(
                    tool_name="web_search",
                    tool_type="function",
                    run_id=run_id,
                    run_version=run_version,
                    step_index=run_ctx["step_index"],
                    arguments={"query": formatted_query, "max_results": 5},
                ) as tool_ctx:
                    search_result = web_search(formatted_query)
                    all_results.extend(search_result["results"])
                    sources.extend(r["url"] for r in search_result["results"])
                    tool_ctx["result_preview"] = f"Found {search_result['result_count']} results"

            # ── Step 4: Document analysis ───────────────────────────────────
            with trace_tool_call(
                tool_name="document_analyzer",
                tool_type="function",
                run_id=run_id,
                run_version=run_version,
                step_index=run_ctx["step_index"],
                arguments={"document_count": len(all_results), "focus": query[:50]},
            ) as tool_ctx:
                analysis = analyze_documents(all_results, focus=query)
                tool_ctx["result_preview"] = f"{analysis['document_count']} docs, confidence={analysis['confidence']}"

            # ── Step 5: Memory write ────────────────────────────────────────
            with trace_tool_call(
                tool_name="memory_write",
                tool_type="storage",
                run_id=run_id,
                run_version=run_version,
                step_index=run_ctx["step_index"],
                arguments={"key": f"topic:{query[:30]}"},
            ) as tool_ctx:
                mem_write_result = memory_write(
                    f"topic:{query[:30]}",
                    {"key_points": analysis["key_points"], "query": query},
                    run_id,
                )
                tool_ctx["result_preview"] = "Stored findings in memory"

            # ── Step 6: Synthesis ───────────────────────────────────────────
            synth_result = self._call_llm(
                step="synthesize",
                prompt=(
                    f"Synthesize an answer for: {query}\n\n"
                    f"Key points:\n{json.dumps(analysis['key_points'], indent=2)}"
                ),
                model=model,
                step_type=AgentStepType.SYNTHESIS,
                step_index=run_ctx["step_index"],
                run_id=run_id,
                run_version=run_version,
                query=query,
                source_count=len(all_results),
            )
            total_tokens += synth_result.input_tokens + synth_result.output_tokens
            total_cost += estimate_cost_usd(model, synth_result.input_tokens, synth_result.output_tokens)

            # ── Step 7: Self-evaluation ───────────────────────────────────
            eval_result = self._call_llm(
                step="evaluate",
                prompt=f"Evaluate this answer for query '{query}':\n{synth_result.content[:1000]}",
                model=model,
                step_type=AgentStepType.EVALUATION,
                step_index=run_ctx["step_index"],
                run_id=run_id,
                run_version=run_version,
            )
            total_tokens += eval_result.input_tokens + eval_result.output_tokens
            total_cost += estimate_cost_usd(model, eval_result.input_tokens, eval_result.output_tokens)

            evaluation = json.loads(eval_result.content)

            # Record routing decision
            try:
                metrics = get_agent_metrics()
                decision = "retry" if evaluation.get("needs_retry") else "accept"
                metrics.record_decision(decision=decision, run_version=run_version)
            except RuntimeError:
                pass

            # Update run context for root span finalization
            run_ctx["total_cost_usd"] = total_cost
            run_ctx["total_tokens"] = total_tokens

            from opentelemetry import trace

            span_ctx = trace.get_current_span().get_span_context()

            return AgentResponse(
                answer=synth_result.content,
                run_id=run_id,
                run_version=run_version,
                steps_completed=run_ctx["step_index"],
                total_tokens=total_tokens,
                total_cost_usd=total_cost,
                sources=list(set(sources)),
                confidence=evaluation.get("quality_score", 0.0),
                trace_id=format(span_ctx.trace_id, "032x") if span_ctx.is_valid else "",
                evaluation=evaluation,
            )
