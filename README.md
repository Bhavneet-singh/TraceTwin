# 🔭 TraceTwin

**Full-stack AI agent observability powered entirely by SigNoz.**

TraceTwin instruments a multi-step research agent with production-grade OpenTelemetry telemetry — traces, metrics, and logs — so every LLM call, tool invocation, memory access, and routing decision is visible, measurable, and debuggable in SigNoz.

> **Hackathon:** Agents of SigNoz WeMakeDevs — Track 1: AI & Agent Observability

---

## Problem Statement

Modern AI agents are black boxes. When they fail, become slow, expensive, or produce bad outputs, developers have poor visibility. Traditional logs capture *what* happened but not *why*, *how much it cost*, or *which step broke*.

**TraceTwin** solves this by creating a deep observability layer where **SigNoz is the hero**:

| Challenge | TraceTwin + SigNoz Solution |
|-----------|----------------------------|
| Opaque agent steps | Nested OTel spans for every LLM call, tool, memory op |
| Runaway costs | Custom `tracetwin.cost.estimated_usd` metrics + alerts |
| Slow responses | Per-step latency histograms with p95 breakdown |
| Bad outputs | Self-evaluation spans with confidence scores |
| Version comparison | `run_version` attribute for v1 vs v2 A/B in dashboards |
| Root cause analysis | Correlated traces → logs → metrics → exceptions in SigNoz |
| AI-assisted debugging | SigNoz Noz / MCP: *"Why did this agent run fail?"* |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   TraceTwin Research Agent                   │
│  ┌─────────┐  ┌──────────┐  ┌────────┐  ┌──────────────┐  │
│  │ Planning│→ │Web Search│→ │ Analyze│→ │  Synthesize  │  │
│  │  (LLM)  │  │  (Tool)  │  │ (Tool) │  │    (LLM)     │  │
│  └────┬────┘  └────┬─────┘  └───┬────┘  └──────┬───────┘  │
│       │            │            │               │          │
│       └────────────┴────────────┴───────────────┘          │
│                         │                                   │
│              OpenTelemetry SDK (Manual + Auto)                │
│         Traces │ Metrics │ Logs │ GenAI Semconv              │
└─────────────────────────┬───────────────────────────────────┘
                          │ OTLP gRPC :4317
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                     SigNoz Backend                           │
│  OTel Collector → ClickHouse → Query Service                  │
└─────────────────────────┬───────────────────────────────────┘
                          │
          ┌───────────────┼───────────────┐
          ▼               ▼               ▼
    ┌──────────┐   ┌────────────┐   ┌──────────┐
    │  Traces  │   │  Dashboards │   │  Alerts  │
    │ Waterfall│   │  Query Bldr │   │  Rules   │
    └──────────┘   └────────────┘   └──────────┘
                          │
                    ┌─────▼─────┐
                    │ Noz / MCP │  ← "Compare run v1 vs v2"
                    └───────────┘
                          │
                    ┌─────▼─────┐
                    │ Streamlit │  (optional wrapper UI)
                    └───────────┘
```

---

## Project Structure

```
tracetwin/
├── README.md                          # This file
├── docker-compose.yml                 # SigNoz + agent stack
├── casting.yaml                       # SigNoz Foundry config (modern install)
├── Dockerfile                         # Agent container
├── requirements.txt
├── .env.example
│
├── agent/                             # AI Agent
│   ├── main.py                        # FastAPI server
│   ├── config.py                      # Settings
│   ├── research_agent.py              # Multi-step research workflow
│   └── tools/
│       ├── web_search.py              # Simulated web search
│       ├── memory_store.py            # Agent memory read/write
│       └── document_analyzer.py       # Document analysis
│
├── observability/                     # OpenTelemetry layer (★ core)
│   ├── setup.py                       # Tracer/Meter/Logger providers
│   ├── attributes.py                  # GenAI semantic conventions
│   ├── cost_calculator.py             # Token cost estimation
│   ├── logging_bridge.py              # Trace-correlated logs
│   └── instrumentations/
│       ├── agent.py                   # Root agent spans
│       ├── llm.py                     # LLM call spans
│       ├── tools.py                   # Tool execution spans
│       └── metrics.py                 # Custom metrics
│
├── dashboards/                        # SigNoz dashboard configs
│   ├── PANELS.md                      # Query Builder panel recipes
│   ├── agent_performance.json
│   └── cost_efficiency.json
│
├── alerts/
│   └── alert_rules.yaml               # Cost, latency, error alerts
│
├── signoz/
│   └── otel-collector-config.yaml     # OTel Collector pipeline
│
├── streamlit/
│   └── app.py                         # Optional wrapper UI
│
└── scripts/
    └── run_demo.py                    # Generate sample traces
```

---

## Quick Start

### Prerequisites

- Docker 20.10+ with Docker Compose v2
- 4GB+ RAM allocated to Docker
- (Optional) OpenAI API key for real LLM calls

### 1. Clone and configure

```bash
cd tracetwin
cp .env.example .env
# Edit .env if you have an OpenAI key; otherwise mock mode works out of the box
```

### 2. Start SigNoz + Agent

```bash
docker compose up -d
```

Wait ~2 minutes for SigNoz to initialize, then verify:

| Service | URL |
|---------|-----|
| **SigNoz UI** | http://localhost:8080 |
| **TraceTwin API** | http://localhost:8000/docs |
| **Streamlit UI** | `docker compose --profile ui up -d` → http://localhost:8501 |

### 3. Generate traces

```bash
# Via API
curl -X POST http://localhost:8000/research \
  -H "Content-Type: application/json" \
  -d '{"query": "How to observe AI agents with OpenTelemetry?"}'

# Run v1 vs v2 comparison
curl -X POST http://localhost:8000/research/compare \
  -H "Content-Type: application/json" \
  -d '{"query": "Best practices for AI agent cost monitoring"}'

# Or use the demo script (local Python)
pip install -r requirements.txt
python scripts/run_demo.py --compare --count 3
```

### 4. Explore in SigNoz

1. Open http://localhost:8080
2. Go to **Traces** → Filter: `service.name = tracetwin-research-agent`
3. Click any trace → see nested waterfall:

```
agent.research tracetwin-research-agent          [root span]
├── chat mock-llm-v1                             [planning]
├── agent.step memory_check
│   └── tool.execute memory_read
├── tool.execute web_search
├── tool.execute document_analyzer
├── tool.execute memory_write
├── chat mock-llm-v1                             [synthesis]
└── chat mock-llm-v1                             [evaluation]
```

4. Click **Logs** tab on the trace → correlated log entries
5. Go to **Metrics** → search `tracetwin.*`
6. Import dashboards from `dashboards/` (see `dashboards/PANELS.md`)

---

## Instrumentation Highlights

TraceTwin follows **OpenTelemetry GenAI semantic conventions** with rich custom attributes:

### Span Attributes (per LLM call)
| Attribute | Example |
|-----------|---------|
| `gen_ai.operation.name` | `chat` |
| `gen_ai.provider.name` | `openai` |
| `gen_ai.request.model` | `gpt-4o-mini` |
| `gen_ai.usage.input_tokens` | `450` |
| `gen_ai.usage.output_tokens` | `180` |
| `tracetwin.step.type` | `planning` |
| `tracetwin.cost.estimated_usd` | `0.000135` |
| `tracetwin.context.window.used_pct` | `7.7` |
| `tracetwin.run.version` | `v1` |

### Custom Metrics
| Metric | Type | Purpose |
|--------|------|---------|
| `tracetwin.tokens.input` | Counter | Input token tracking |
| `tracetwin.tokens.output` | Counter | Output token tracking |
| `tracetwin.cost.estimated_usd` | Counter | Cost per model/step/version |
| `tracetwin.step.latency` | Histogram | Per-step latency distribution |
| `tracetwin.llm.latency` | Histogram | LLM-specific latency |
| `tracetwin.tool.latency` | Histogram | Tool execution latency |
| `tracetwin.agent.runs` | Counter | Success/error run counts |
| `tracetwin.tool.failures` | Counter | Tool failure tracking |
| `tracetwin.decisions` | Counter | Agent routing decisions |

### Correlated Logs
Every log entry includes `trace_id` and `span_id` for one-click navigation from trace to log in SigNoz.

---

## SigNoz Dashboards

Four dashboard groups (detailed queries in `dashboards/PANELS.md`):

1. **Agent Performance Overview** — run rate, success rate, latency
2. **Step-by-Step Breakdown** — latency by step type, tool heatmap
3. **Cost & Efficiency Trends** — token usage, cost over time, context window
4. **Model Version Comparison** — v1 vs v2 side-by-side

---

## Alerts

Pre-configured alert rules in `alerts/alert_rules.yaml`:

- High agent cost (>$0.05/min)
- High LLM latency (p95 > 5s)
- Agent error rate > 10%
- Tool failure spikes
- Context window usage > 80%

Import via SigNoz UI → Alerts → New Alert Rule.

---

## SigNoz Noz / MCP Integration

Enable the [SigNoz MCP server](https://signoz.io/docs/signoz-mcp-server/) and ask:

- *"Why did the last agent run fail?"*
- *"Compare token usage between v1 and v2 runs"*
- *"Show me the slowest planning steps this hour"*
- *"What's driving the cost spike?"*

---

## Demo Flow (Hackathon Submission)

### Live Demo Script (~5 minutes)

1. **Show the problem** (30s)
   - "AI agents are black boxes — when they fail, we're blind"

2. **Start the stack** (30s)
   ```bash
   docker compose up -d
   ```

3. **Run the agent** (1min)
   - POST to `/research` with a query
   - Show the API response with trace_id and cost

4. **SigNoz Traces** (1.5min)
   - Open trace waterfall — expand nested spans
   - Highlight GenAI attributes on LLM spans
   - Show trace → logs correlation

5. **SigNoz Metrics & Dashboards** (1min)
   - Show `tracetwin.cost.estimated_usd` chart
   - Show step latency breakdown
   - Run v1 vs v2 comparison

6. **Alerts & Noz** (30s)
   - Show alert rules
   - Ask Noz: "Why did this run cost more than average?"

7. **Why TraceTwin wins** (30s)
   - See "Why This Wins Track 1" below

### Screenshots to Capture

1. Trace waterfall with 7+ nested spans
2. LLM span attributes panel (tokens, cost, model)
3. Custom metrics dashboard (cost + latency)
4. v1 vs v2 comparison chart
5. Alert rule configuration
6. Trace → Logs correlated view

---

## Why This Wins Track 1

| Criteria | TraceTwin Delivery |
|----------|-------------------|
| **SigNoz as hero** | Every feature lives in SigNoz — zero custom monitoring UI needed |
| **Depth of instrumentation** | 15+ span attributes, 9 custom metrics, 3 signal types (traces/metrics/logs) |
| **GenAI semantic conventions** | Full `gen_ai.*` + `tracetwin.*` attribute schema |
| **Production-like quality** | Context managers, error recording, cost estimation, retry decisions |
| **Creative dashboards** | 4 dashboard groups with Query Builder recipes |
| **Alerts** | 6 pre-built rules for cost, latency, errors, anomalies |
| **AI-assisted investigation** | Noz/MCP integration for natural language debugging |
| **A/B comparison** | Built-in v1 vs v2 run comparison for prompt/model experiments |
| **Zero external deps for demo** | Mock LLM mode works without API keys |
| **Simple stack** | Python + FastAPI + OTel + SigNoz — no extra databases |

---

## Local Development (without Docker)

```bash
# Terminal 1: Start SigNoz (requires Foundry or standalone install)
foundryctl cast -f casting.yaml

# Terminal 2: Run agent locally
pip install -r requirements.txt
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export TRACETWIN_MOCK_LLM=true
uvicorn agent.main:app --reload --port 8000

# Terminal 3: Generate demo data
python scripts/run_demo.py --compare
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | OpenAI key (mock mode if empty) |
| `TRACETWIN_MOCK_LLM` | `true` | Use deterministic mock LLM |
| `TRACETWIN_RUN_VERSION` | `v1` | Default run version tag |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://localhost:4317` | SigNoz OTLP endpoint |
| `OTEL_SERVICE_NAME` | `tracetwin-research-agent` | Service name in SigNoz |
| `SIGNOZ_UI_URL` | `http://localhost:8080` | For trace deep-links |

---

## License

MIT — Built for the Agents of SigNoz WeMakeDevs Hackathon.
