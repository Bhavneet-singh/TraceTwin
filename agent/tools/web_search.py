"""
Simulated web search tool for the research agent.

In production, replace with Tavily/SerpAPI — instrumentation stays the same.
"""

from __future__ import annotations

import hashlib
import time
from typing import Any


# Deterministic mock results keyed by query hash
_MOCK_KNOWLEDGE: dict[str, list[dict[str, str]]] = {
    "opentelemetry": [
        {
            "title": "OpenTelemetry GenAI Semantic Conventions",
            "url": "https://opentelemetry.io/docs/specs/semconv/gen-ai/",
            "snippet": "Standardized attributes for LLM, agent, and tool spans including token usage.",
        },
        {
            "title": "OpenTelemetry Python SDK",
            "url": "https://opentelemetry.io/docs/languages/python/",
            "snippet": "Auto and manual instrumentation for traces, metrics, and logs.",
        },
    ],
    "signoz": [
        {
            "title": "SigNoz — Open Source Observability",
            "url": "https://signoz.io/",
            "snippet": "OpenTelemetry-native APM with traces, metrics, logs, dashboards, and alerts.",
        },
        {
            "title": "SigNoz MCP Server",
            "url": "https://signoz.io/docs/signoz-mcp-server/",
            "snippet": "Ask Noz AI teammate questions about your telemetry data.",
        },
    ],
    "ai agents": [
        {
            "title": "Building Observable AI Agents",
            "url": "https://signoz.io/blog/ai-agent-observability/",
            "snippet": "Best practices for tracing multi-step agent workflows with OpenTelemetry.",
        },
    ],
}


def web_search(query: str, max_results: int = 5) -> dict[str, Any]:
    """
    Search the web for information related to the query.

    Returns structured results for downstream analysis.
    """
    time.sleep(0.15)  # Simulate network latency

    query_lower = query.lower()
    results: list[dict[str, str]] = []

    for keyword, docs in _MOCK_KNOWLEDGE.items():
        if keyword in query_lower:
            results.extend(docs)

    if not results:
        # Generate deterministic mock results from query hash
        seed = int(hashlib.md5(query.encode()).hexdigest()[:8], 16)
        results = [
            {
                "title": f"Research result {i + 1} for: {query[:50]}",
                "url": f"https://example.com/article/{seed + i}",
                "snippet": f"Relevant information about '{query}' from source {i + 1}. "
                f"Contains analysis and key findings.",
            }
            for i in range(min(max_results, 3))
        ]

    return {
        "query": query,
        "result_count": len(results[:max_results]),
        "results": results[:max_results],
        "search_latency_ms": 150,
    }
