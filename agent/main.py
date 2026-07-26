"""
TraceTwin FastAPI server — exposes the research agent with auto-instrumentation.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agent.config import settings
from agent.research_agent import AgentResponse, ResearchAgent
from observability.setup import init_observability, shutdown_observability

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_agent: ResearchAgent | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize OTel on startup, flush on shutdown."""
    init_observability()
    global _agent
    _agent = ResearchAgent()
    logger.info("TraceTwin agent ready", extra={"mock_mode": settings.use_mock_llm})
    yield
    shutdown_observability()


app = FastAPI(
    title="TraceTwin Research Agent",
    description="Multi-step AI agent with deep SigNoz observability",
    version="1.0.0",
    lifespan=lifespan,
)

# Auto-instrument FastAPI AFTER app creation
try:
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

    FastAPIInstrumentor.instrument_app(app)
except ImportError:
    logger.warning("FastAPI OTel instrumentation not available")


class ResearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=2000, examples=["How to observe AI agents with OpenTelemetry?"])
    run_version: str = Field(default="v1", pattern="^v[12]$", description="v1 or v2 for A/B comparison")


class ResearchResponse(BaseModel):
    answer: str
    run_id: str
    run_version: str
    steps_completed: int
    total_tokens: int
    total_cost_usd: float
    confidence: float
    trace_id: str
    signoz_trace_url: str
    sources: list[str]
    evaluation: dict[str, Any]


class HealthResponse(BaseModel):
    status: str
    service: str
    mock_llm: bool
    signoz_ui: str


@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="healthy",
        service=settings.otel_service_name,
        mock_llm=settings.use_mock_llm,
        signoz_ui=settings.signoz_ui_url,
    )


@app.post("/research", response_model=ResearchResponse)
async def research(request: ResearchRequest):
    """Run the multi-step research agent. Full trace exported to SigNoz."""
    if _agent is None:
        raise HTTPException(status_code=503, detail="Agent not initialized")

    try:
        result: AgentResponse = _agent.run(query=request.query, run_version=request.run_version)
    except Exception as exc:
        logger.exception("Research failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    trace_url = f"{settings.signoz_ui_url}/trace/{result.trace_id}?relativeTime=1h"

    return ResearchResponse(
        answer=result.answer,
        run_id=result.run_id,
        run_version=result.run_version,
        steps_completed=result.steps_completed,
        total_tokens=result.total_tokens,
        total_cost_usd=round(result.total_cost_usd, 6),
        confidence=result.confidence,
        trace_id=result.trace_id,
        signoz_trace_url=trace_url,
        sources=result.sources,
        evaluation=result.evaluation,
    )


@app.post("/research/compare")
async def research_compare(request: ResearchRequest):
    """Run the same query with v1 and v2 for SigNoz comparison dashboards."""
    if _agent is None:
        raise HTTPException(status_code=503, detail="Agent not initialized")

    results = {}
    for version in ("v1", "v2"):
        result = _agent.run(query=request.query, run_version=version)
        results[version] = {
            "run_id": result.run_id,
            "total_tokens": result.total_tokens,
            "total_cost_usd": round(result.total_cost_usd, 6),
            "confidence": result.confidence,
            "trace_id": result.trace_id,
            "signoz_trace_url": f"{settings.signoz_ui_url}/trace/{result.trace_id}?relativeTime=1h",
        }

    return {"query": request.query, "comparison": results}
