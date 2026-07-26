"""
Document analysis tool — extracts key points from search results.
"""

from __future__ import annotations

import time
from typing import Any


def analyze_documents(documents: list[dict[str, str]], focus: str = "") -> dict[str, Any]:
    """
    Analyze a list of document snippets and extract structured insights.

    Args:
        documents: List of {title, url, snippet} dicts from web search.
        focus: Optional focus area for analysis.
    """
    time.sleep(0.2)  # Simulate processing

    key_points: list[str] = []
    sources: list[str] = []

    for i, doc in enumerate(documents):
        title = doc.get("title", f"Document {i + 1}")
        snippet = doc.get("snippet", "")
        sources.append(doc.get("url", ""))
        key_points.append(f"[{title}] {snippet[:120]}...")

    return {
        "focus": focus or "general",
        "document_count": len(documents),
        "key_points": key_points,
        "sources": sources,
        "confidence": min(0.95, 0.6 + len(documents) * 0.1),
        "analysis_latency_ms": 200,
    }
