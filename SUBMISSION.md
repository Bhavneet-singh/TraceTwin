# 🔭 TraceTwin — Full-Stack AI Agent Observability Powered by SigNoz

> **Hackathon Submission:** Agents of SigNoz WeMakeDevs — Track 1: AI & Agent Observability  
> **Project Repository:** [TraceTwin Repository](file:///d:/signoz-hackathon/tracetwin)  
> **Target Platform:** SigNoz (OpenTelemetry-Native APM)

---

## 🏆 Executive Summary

**TraceTwin** is an end-to-end, production-grade AI Agent Observability platform built entirely on **SigNoz** and **OpenTelemetry**. 

As multi-step autonomous AI agents become mainstream, they introduce critical operational challenges: unpredictable execution latency, hidden tool failures, runaway token costs, and opaque reasoning loops. Traditional APMs treat LLM calls as generic HTTP requests, failing to provide visibility into prompt contexts, token usage, tool invocations, or multi-step execution graphs.

**TraceTwin** solves this by instrumenting an autonomous multi-step research agent with complete OpenTelemetry coverage across **Traces**, **Metrics**, **Logs**, and **GenAI Semantic Conventions**. Every step—from task decomposition, web search, document analysis, memory retrieval, synthesis, to self-evaluation—is rendered as a rich, nested span tree in SigNoz.

---

## 💥 The Problem: AI Agents are Opaque Black Boxes

| Challenge | Impact on Production AI Agents | How TraceTwin + SigNoz Solves It |
| :--- | :--- | :--- |
| **Opaque Execution Graphs** | Multi-step agents execute complex sub-tasks, making it impossible to identify which step stalled or failed. | **Nested OTel Spans**: Every planning, tool, memory, and synthesis step is visualized as a hierarchical waterfall in SigNoz. |
| **Unpredictable Token Costs** | Autonomous retry loops or expanded context windows trigger massive budget overruns without notice. | **Real-Time Cost Tracking**: Emits custom `tracetwin.cost.estimated_usd` and token metrics per model and version with alert thresholds. |
| **Silent Tool & Memory Failures** | Web searches or memory reads fail silently, leading to hallucinated agent outputs. | **Correlated Exception Spans**: Tool exceptions, status codes, and error tracebacks are attached directly to spans. |
| **Lack of A/B Version Visibility** | Prompt tweaks or model upgrades (e.g. GPT-4o vs Claude 3.5) lack comparative performance benchmarks. | **Version Attribute Tagging**: `tracetwin.run.version` attribute enables side-by-side v1 vs v2 latency, cost, and confidence comparison. |
| **Disconnected Logs & Traces** | Console logs cannot be linked to the specific LLM invocation that produced them. | **Trace Context Injection**: Automatically injects `trace_id` and `span_id` into Python logging calls for 1-click trace-to-log navigation in SigNoz. |

---

## 🏗 System Architecture & Telemetry Pipeline

```
┌──────────────────────────────────────────────────────────────────────────────────┐
│                             TraceTwin Research Agent                             │
│                                                                                  │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐ │
│  │ 1. Planning  │ ──► │ 2. Web Search│ ──► │ 3. Analyzing │ ──► │4. Synthesis  │ │
│  │   (LLM)      │     │    (Tool)    │     │    (Tool)    │     │   (LLM)      │ │
│  └──────┬───────┘     └──────┬───────┘     └──────┬───────┘     └──────┬───────┘ │
│         │                    │                    │                    │         │
│         └────────────────────┴──────────┬─────────┴────────────────────┘         │
│                                         │ 5. Self-Evaluation (LLM)               │
│                                         ▼                                        │
│                   OpenTelemetry SDK (Manual + Auto Instrumentation)               │
│               Traces │ Metrics │ Logs │ GenAI Semantic Conventions               │
└─────────────────────────────────────────┬────────────────────────────────────────┘
                                          │ OTLP gRPC (:4317)
                                          ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│                                 SigNoz Stack                                     │
│  ┌────────────────────────┐    ┌────────────────────┐    ┌─────────────────────┐ │
│  │ OTel Collector         │ ──►│ ClickHouse Storage │ ──►│ SigNoz Query Engine │ │
│  └────────────────────────┘    └────────────────────┘    └──────────┬──────────┘ │
└──────────────────────────────────────────────────────────────────────────────────┘
                                                                      │
                        ┌─────────────────────────────────────────────┼─────────────────────────────────────────────┐
                        ▼                                             ▼                                             ▼
          ┌───────────────────────────┐                 ┌───────────────────────────┐                 ┌───────────────────────────┐
          │    SigNoz Trace Viewer    │                 │   Custom Dashboards       │                 │  SigNoz Noz / MCP Engine  │
          │ Waterfall & Span Context  │                 │ Performance, Cost, A/B    │                 │ AI-Assisted Root Cause    │
          └───────────────────────────┘                 └───────────────────────────┘                 └───────────────────────────┘
```

---

## 📐 OpenTelemetry & Semantic Conventions Design

TraceTwin implements official **OpenTelemetry GenAI Semantic Conventions** and extends them with domain-specific agent attributes.

### 1. Span Hierarchy & Semantic Naming

- **Root Span:** `agent.research` — Wraps the entire agent execution cycle.
- **Agent Step Spans:** `agent.step` — Represents logical phases (e.g., `planning`, `memory_check`, `tool_execution`, `synthesis`, `evaluation`).
- **LLM Call Spans:** `chat {model_name}` — Captures individual LLM requests.
- **Tool Spans:** `tool.execute` — Captures external tool operations (`web_search`, `memory_store`, `document_analyzer`).

```
agent.research tracetwin-research-agent                        [Root Span]
├── agent.step planning
│   └── chat mock-llm-v1                                       [LLM Planning Call]
├── agent.step memory_check
│   └── tool.execute memory_read                               [Memory Store Read]
├── agent.step tool_execution
│   ├── tool.execute web_search                                [DuckDuckGo Search]
│   └── tool.execute document_analyzer                         [Document Summarizer]
├── agent.step memory_update
│   └── tool.execute memory_write                              [Memory Store Write]
├── agent.step synthesis
│   └── chat mock-llm-v1                                       [LLM Answer Synthesis]
└── agent.step evaluation
    └── chat mock-llm-v1                                       [LLM Self-Evaluation]
```

### 2. Custom Attributes Matrix

| Span Type | Attribute Key | Example Value | Description |
| :--- | :--- | :--- | :--- |
| **All Spans** | `service.name` | `tracetwin-research-agent` | Service identifier |
| **All Spans** | `tracetwin.run.version` | `v1` / `v2` | Agent configuration version for A/B testing |
| **All Spans** | `tracetwin.run.id` | `02b96f43-0007-4020-a8ea...` | Unique execution run identifier |
| **LLM Spans** | `gen_ai.operation.name` | `chat` | GenAI operation name |
| **LLM Spans** | `gen_ai.provider.name` | `openai` / `mock` | LLM provider |
| **LLM Spans** | `gen_ai.request.model` | `gpt-4o-mini` | Target model requested |
| **LLM Spans** | `gen_ai.usage.input_tokens` | `450` | Prompt token count |
| **LLM Spans** | `gen_ai.usage.output_tokens` | `180` | Completion token count |
| **LLM Spans** | `tracetwin.cost.estimated_usd` | `0.000315` | Calculated USD cost for the call |
| **Tool Spans** | `tracetwin.tool.name` | `web_search` | Executed tool name |
| **Tool Spans** | `tracetwin.tool.success` | `true` | Tool execution status |
| **Root Span** | `tracetwin.decision.confidence` | `0.87` | Agent self-evaluated answer confidence |

### 3. Emitted Custom Metrics

- **`tracetwin.agent.runs`**: Counter of total agent executions (Labels: `status`, `run_version`).
- **`tracetwin.cost.estimated_usd`**: Counter of accumulated token costs in USD (Labels: `model`, `run_version`, `step_type`).
- **`tracetwin.tokens.input` / `tracetwin.tokens.output`**: Counters of input and output token consumption.
- **`tracetwin.step.latency`**: Histogram of execution duration per step type (Labels: `step_type`).
- **`tracetwin.tool.invocations`**: Counter of tool executions (Labels: `tool_name`, `status`).

---

## 🚀 Quick Start & Setup Guide

### Prerequisites

- **Docker Desktop** (20.10+) with Docker Compose v2
- **RAM Allocation:** 4GB+ allocated to Docker engine
- Python 3.10+ (optional, for local client testing)

### Step 1: Clone Repository & Configure Environment

```powershell
git clone https://github.com/your-repo/tracetwin.git
cd tracetwin
cp .env.example .env
```

*(Note: Mock mode works out of the box without requiring external LLM API keys).*

### Step 2: Launch SigNoz & TraceTwin Stack

```powershell
docker compose up -d
```

Docker Compose spins up 5 containers:
1. `tracetwin-zookeeper`: Coordination engine for ClickHouse.
2. `tracetwin-clickhouse`: Telemetry database.
3. `tracetwin-init-clickhouse`: Schema initializer for SigNoz databases (`signoz_traces`, `signoz_metrics`, `signoz_logs`).
4. `tracetwin-signoz`: SigNoz APM web interface & query engine.
5. `tracetwin-otel-collector`: OpenTelemetry collector listening on gRPC `:4317`.
6. `tracetwin-agent`: FastAPI AI research agent.

### Step 3: Access SigNoz UI & Skip Corporate Mail Requirement

1. Open **[http://localhost:8080](http://localhost:8080)** in your browser.
2. On the initial registration screen:
   - **First Name:** `Admin`
   - **Last Name:** `User`
   - **Work Email:** Use any dummy address like `admin@mycompany.local` or `admin@test.com`.
   - **Organization:** `TraceTwin`
3. Click **Create Account** to log straight in.

---

## 🧪 Triggering Agent Telemetry & Testing

### Option A: Via REST API Endpoint

Send a research request to the agent:

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/research" `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"query":"How to observe AI agents with OpenTelemetry and SigNoz?"}' | ConvertTo-Json -Depth 5
```

**Sample API Response:**
```json
{
  "answer": "Based on my research, How to observe AI agents... requires comprehensive observability...",
  "run_id": "02b96f43-0007-4020-a8ea-a53b904a6eaf",
  "run_version": "v1",
  "steps_completed": 4,
  "total_tokens": 2500,
  "total_cost_usd": 0.0012,
  "confidence": 0.87,
  "trace_id": "d13c078f4ed4a6b5085e62a344bd087e",
  "signoz_trace_url": "http://localhost:8080/trace/d13c078f4ed4a6b5085e62a344bd087e?relativeTime=1h"
}
```

### Option B: Trigger A/B Version Comparison (v1 vs v2)

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/research/compare" `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"query":"Best practices for AI agent cost monitoring"}' | ConvertTo-Json -Depth 5
```

### Option C: Run Local Demo Generator Script

```powershell
python scripts/run_demo.py --compare --count 5
```

### Option D: Streamlit Web UI

```powershell
docker compose --profile ui up -d
```
Open **[http://localhost:8501](http://localhost:8501)** to use the interactive chat interface.

---

## 📊 SigNoz Dashboard & Query Builder Configuration

TraceTwin provides pre-built dashboard templates in `dashboards/`:

### 1. Agent Performance Overview
- **Run Rate Panel:** Time-series of `tracetwin.agent.runs` grouped by `status` and `run_version`.
- **Success Rate Stat:** `sum(rate(tracetwin_agent_runs_total{status="success"}[5m])) / sum(rate(tracetwin_agent_runs_total[5m])) * 100`.
- **Latency Percentiles:** p50, p95, and p99 durations for `gen_ai.operation.name = invoke_agent`.

### 2. Cost & Token Efficiency Dashboard
- **Estimated Cost Over Time:** Stacked area chart of `tracetwin.cost.estimated_usd` grouped by `model`.
- **Token Breakdown:** Line chart comparing `tracetwin.tokens.input` vs `tracetwin.tokens.output`.
- **Confidence Tracking:** Time-series of `tracetwin.decision.confidence`.

### 3. A/B Version Comparison Dashboard
- Filter panel by `tracetwin.run.version = v1` vs `tracetwin.run.version = v2`.
- Side-by-side comparison of execution latency, token efficiency, and tool usage across prompt iterations.

---

## 🤖 SigNoz Noz / MCP Integration

With SigNoz MCP server enabled, AI assistants (or SigNoz Noz) can interact directly with your agent telemetry:

> **Query:** *"Why did agent run 02b96f43 fail?"*  
> **Noz Response:** *"Span `tool.execute document_analyzer` threw a `TimeoutError` at 16:12:04 UTC after 5.02s while processing external PDF source."*

> **Query:** *"Compare p95 latency between version v1 and v2."*  
> **Noz Response:** *"Version v2 has a 24% lower p95 latency (1.82s vs 2.40s) due to parallelized tool execution."*

---

## 🛠 File Structure & Core Code Map

- [docker-compose.yml](file:///d:/signoz-hackathon/tracetwin/docker-compose.yml): Main stack orchestrator.
- [signoz/clickhouse-override.xml](file:///d:/signoz-hackathon/tracetwin/signoz/clickhouse-override.xml): IPv4-only bind configuration for ClickHouse.
- [agent/main.py](file:///d:/signoz-hackathon/tracetwin/agent/main.py): FastAPI application routes.
- [agent/research_agent.py](file:///d:/signoz-hackathon/tracetwin/agent/research_agent.py): Multi-step agent implementation & mock LLM engine.
- [observability/setup.py](file:///d:/signoz-hackathon/tracetwin/observability/setup.py): OpenTelemetry tracer, meter, and logger providers.
- [observability/attributes.py](file:///d:/signoz-hackathon/tracetwin/observability/attributes.py): GenAI semantic convention helper functions.
- [observability/cost_calculator.py](file:///d:/signoz-hackathon/tracetwin/observability/cost_calculator.py): Token pricing engine for GPT-4o, GPT-4o-mini, Claude 3.5, etc.
- [observability/logging_bridge.py](file:///d:/signoz-hackathon/tracetwin/observability/logging_bridge.py): Python `logging` handler injecting OTel trace context into logs.
- [dashboards/PANELS.md](file:///d:/signoz-hackathon/tracetwin/dashboards/PANELS.md): Query Builder panel specifications for SigNoz.
- [alerts/alert_rules.yaml](file:///d:/signoz-hackathon/tracetwin/alerts/alert_rules.yaml): Pre-configured alert rules for cost spikes and latency degradation.

---

## 🏁 Conclusion

TraceTwin demonstrates how **SigNoz** can serve as the primary, native APM for production AI Agent architectures. By standardizing on OpenTelemetry GenAI semantic conventions, TraceTwin gives developers complete transparency over LLM costs, agent reasoning chains, tool invocations, and model versioning without introducing proprietary vendor lock-in.
