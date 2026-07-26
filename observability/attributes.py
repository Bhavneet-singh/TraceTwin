"""
OpenTelemetry attribute helpers aligned with GenAI semantic conventions.

References:
- https://opentelemetry.io/docs/specs/semconv/gen-ai/
- https://github.com/open-telemetry/semantic-conventions/blob/main/docs/gen-ai/
"""

from __future__ import annotations

from enum import Enum
from typing import Any


class GenAIOperation(str, Enum):
    """gen_ai.operation.name values."""

    CHAT = "chat"
    GENERATE_CONTENT = "generate_content"
    TEXT_COMPLETION = "text_completion"
    EXECUTE_TOOL = "execute_tool"
    INVOKE_AGENT = "invoke_agent"
    RETRIEVE = "retrieve"
    EMBEDDINGS = "embeddings"


class AgentStepType(str, Enum):
    """TraceTwin custom step classification for agent workflows."""

    PLANNING = "planning"
    REASONING = "reasoning"
    TOOL_CALL = "tool_call"
    MEMORY_READ = "memory_read"
    MEMORY_WRITE = "memory_write"
    SYNTHESIS = "synthesis"
    EVALUATION = "evaluation"
    ROUTING = "routing"
    RETRY = "retry"


class TraceTwinAttributes:
    """Central registry of span attribute keys used across TraceTwin."""

    # GenAI standard attributes
    GEN_AI_OPERATION = "gen_ai.operation.name"
    GEN_AI_PROVIDER = "gen_ai.provider.name"
    GEN_AI_REQUEST_MODEL = "gen_ai.request.model"
    GEN_AI_RESPONSE_MODEL = "gen_ai.response.model"
    GEN_AI_REQUEST_TEMPERATURE = "gen_ai.request.temperature"
    GEN_AI_REQUEST_MAX_TOKENS = "gen_ai.request.max_tokens"
    GEN_AI_REQUEST_TOP_P = "gen_ai.request.top_p"
    GEN_AI_USAGE_INPUT_TOKENS = "gen_ai.usage.input_tokens"
    GEN_AI_USAGE_OUTPUT_TOKENS = "gen_ai.usage.output_tokens"
    GEN_AI_USAGE_TOTAL_TOKENS = "gen_ai.usage.total_tokens"
    GEN_AI_RESPONSE_FINISH_REASONS = "gen_ai.response.finish_reasons"
    GEN_AI_TOOL_NAME = "gen_ai.tool.name"
    GEN_AI_TOOL_CALL_ID = "gen_ai.tool.call.id"
    GEN_AI_TOOL_TYPE = "gen_ai.tool.type"
    GEN_AI_AGENT_NAME = "gen_ai.agent.name"
    GEN_AI_AGENT_ID = "gen_ai.agent.id"
    GEN_AI_CONVERSATION_ID = "gen_ai.conversation.id"

    # TraceTwin custom attributes (prefixed to avoid collisions)
    TT_STEP_TYPE = "tracetwin.step.type"
    TT_STEP_INDEX = "tracetwin.step.index"
    TT_STEP_NAME = "tracetwin.step.name"
    TT_RUN_ID = "tracetwin.run.id"
    TT_RUN_VERSION = "tracetwin.run.version"
    TT_PROMPT_VERSION = "tracetwin.prompt.version"
    TT_ESTIMATED_COST_USD = "tracetwin.cost.estimated_usd"
    TT_CONTEXT_WINDOW_USED = "tracetwin.context.window.used_pct"
    TT_CONTEXT_WINDOW_TOKENS = "tracetwin.context.window.tokens"
    TT_DECISION = "tracetwin.decision"
    TT_DECISION_CONFIDENCE = "tracetwin.decision.confidence"
    TT_TOOL_SUCCESS = "tracetwin.tool.success"
    TT_TOOL_LATENCY_MS = "tracetwin.tool.latency_ms"
    TT_MEMORY_KEY = "tracetwin.memory.key"
    TT_MEMORY_OPERATION = "tracetwin.memory.operation"
    TT_QUERY = "tracetwin.query"
    TT_ERROR_CATEGORY = "tracetwin.error.category"
    TT_RETRY_COUNT = "tracetwin.retry.count"
    TT_SOURCE_COUNT = "tracetwin.source.count"


def llm_span_name(operation: GenAIOperation, model: str) -> str:
    """Build span name per GenAI convention: '{operation} {model}'."""
    return f"{operation.value} {model}"


def agent_span_name(agent_name: str, operation: str = "invoke") -> str:
    return f"agent.{operation} {agent_name}"


def tool_span_name(tool_name: str) -> str:
    return f"tool.execute {tool_name}"


def build_llm_attributes(
    *,
    model: str,
    provider: str = "openai",
    operation: GenAIOperation = GenAIOperation.CHAT,
    input_tokens: int = 0,
    output_tokens: int = 0,
    temperature: float | None = None,
    max_tokens: int | None = None,
    finish_reason: str | None = None,
    run_id: str | None = None,
    run_version: str | None = None,
    step_type: AgentStepType | None = None,
    step_index: int | None = None,
    cost_usd: float | None = None,
    context_window_pct: float | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a rich attribute dict for LLM spans."""
    attrs: dict[str, Any] = {
        TraceTwinAttributes.GEN_AI_OPERATION: operation.value,
        TraceTwinAttributes.GEN_AI_PROVIDER: provider,
        TraceTwinAttributes.GEN_AI_REQUEST_MODEL: model,
        TraceTwinAttributes.GEN_AI_RESPONSE_MODEL: model,
        TraceTwinAttributes.GEN_AI_USAGE_INPUT_TOKENS: input_tokens,
        TraceTwinAttributes.GEN_AI_USAGE_OUTPUT_TOKENS: output_tokens,
        TraceTwinAttributes.GEN_AI_USAGE_TOTAL_TOKENS: input_tokens + output_tokens,
    }

    if temperature is not None:
        attrs[TraceTwinAttributes.GEN_AI_REQUEST_TEMPERATURE] = temperature
    if max_tokens is not None:
        attrs[TraceTwinAttributes.GEN_AI_REQUEST_MAX_TOKENS] = max_tokens
    if finish_reason:
        attrs[TraceTwinAttributes.GEN_AI_RESPONSE_FINISH_REASONS] = [finish_reason]
    if run_id:
        attrs[TraceTwinAttributes.TT_RUN_ID] = run_id
    if run_version:
        attrs[TraceTwinAttributes.TT_RUN_VERSION] = run_version
    if step_type:
        attrs[TraceTwinAttributes.TT_STEP_TYPE] = step_type.value
    if step_index is not None:
        attrs[TraceTwinAttributes.TT_STEP_INDEX] = step_index
    if cost_usd is not None:
        attrs[TraceTwinAttributes.TT_ESTIMATED_COST_USD] = round(cost_usd, 6)
    if context_window_pct is not None:
        attrs[TraceTwinAttributes.TT_CONTEXT_WINDOW_USED] = round(context_window_pct, 2)

    if extra:
        attrs.update(extra)
    return attrs
