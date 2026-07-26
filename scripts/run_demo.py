#!/usr/bin/env python3
"""
TraceTwin demo script — generates sample traces for SigNoz dashboards.

Usage:
    python scripts/run_demo.py
    python scripts/run_demo.py --compare   # Run v1 vs v2 comparison
    python scripts/run_demo.py --count 5     # Run multiple queries
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from observability.setup import init_observability, shutdown_observability
from agent.research_agent import ResearchAgent

DEMO_QUERIES = [
    "How to observe AI agents with OpenTelemetry and SigNoz?",
    "What are GenAI semantic conventions for LLM tracing?",
    "Best practices for AI agent cost monitoring",
    "How to set up alerts for high LLM latency?",
    "Compare prompt engineering strategies for research agents",
]


def main() -> None:
    parser = argparse.ArgumentParser(description="TraceTwin demo trace generator")
    parser.add_argument("--compare", action="store_true", help="Run v1 vs v2 comparison")
    parser.add_argument("--count", type=int, default=3, help="Number of queries to run")
    parser.add_argument("--delay", type=float, default=2.0, help="Delay between runs (seconds)")
    args = parser.parse_args()

    print("🔭 TraceTwin Demo — Generating observability data for SigNoz\n")
    init_observability()
    agent = ResearchAgent()

    queries = DEMO_QUERIES[: args.count]

    for i, query in enumerate(queries, 1):
        print(f"\n[{i}/{len(queries)}] Query: {query[:60]}...")

        if args.compare:
            for version in ("v1", "v2"):
                result = agent.run(query=query, run_version=version)
                print(
                    f"  ✅ {version}: {result.total_tokens} tokens, "
                    f"${result.total_cost_usd:.6f}, trace={result.trace_id[:16]}..."
                )
        else:
            result = agent.run(query=query)
            print(
                f"  ✅ Done: {result.steps_completed} steps, {result.total_tokens} tokens, "
                f"${result.total_cost_usd:.6f}, confidence={result.confidence:.2f}"
            )
            print(f"  🔗 Trace ID: {result.trace_id}")

        if i < len(queries):
            time.sleep(args.delay)

    shutdown_observability()
    print("\n✨ Demo complete! Open SigNoz UI: http://localhost:8080")
    print("   → Traces: filter by service.name = tracetwin-research-agent")
    print("   → Metrics: search for tracetwin.* custom metrics")
    print("   → Logs: correlate via trace_id from any span")


if __name__ == "__main__":
    main()
