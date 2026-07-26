# Building TraceTwin: Full-Stack AI Agent Observability with SigNoz and OpenTelemetry

When building multi-step AI agents, standard logging tools quickly fall short. An agent might plan sub-tasks, execute web searches, read from a memory store, analyze documents, and synthesize a final response. But when a request takes 15 seconds, fails silently, or burns through thousands of tokens, answering basic questions becomes painful:

- *Which specific tool call caused the latency spike?*
- *How many tokens did each step consume, and what was the dollar cost?*
- *Why did the agent hallucinate or fail on step 3?*
- *Did our new prompt (v2) actually perform better than v1?*

To solve this, we built **TraceTwin** for the **Agents of SigNoz Hackathon**. TraceTwin is an open-source, multi-step AI research agent instrumented from the ground up with OpenTelemetry and powered by **SigNoz**.

---

## 1. The Architecture

TraceTwin consists of a multi-step Python agent backed by a full SigNoz observability stack:

```
┌─────────────────────────────────────────────────────────────┐
│                   TraceTwin Research Agent                  │
│  ┌─────────┐  ┌──────────┐  ┌────────┐  ┌──────────────┐  │
│  │ Planning│→ │Web Search│→ │ Analyze│→ │  Synthesize  │  │
│  │  (LLM)  │  │  (Tool)  │  │ (Tool) │  │    (LLM)     │  │
│  └─────────┘  └──────────┘  └────────┘  └──────────────┘  │
│                         │                                   │
│            OpenTelemetry Python SDK                         │
│         Traces │ Metrics │ Logs │ GenAI Semconv             │
└─────────────────────────┬───────────────────────────────────┘
                          │ OTLP gRPC (:4317)
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                     SigNoz Stack                            │
│  OTel Collector ──► ClickHouse ──► SigNoz UI / Dashboards   │
└─────────────────────────────────────────────────────────────┘
```

The stack runs using Docker Compose and includes:
- **FastAPI Agent Engine:** Handles incoming research queries and runs the agent loop.
- **OpenTelemetry SDK:** Instruments LLM calls, tool executions, memory access, and custom metrics.
- **SigNoz OTel Collector:** Receives OTLP telemetry on port `4317` and stores it in ClickHouse.
- **SigNoz UI:** Displays trace waterfalls, custom metric charts, and correlated logs.

---

## 2. Telemetry Design & OpenTelemetry Semconv

We followed OpenTelemetry GenAI semantic conventions to make every step visible in SigNoz.

### Span Hierarchy

Every research query creates a structured span hierarchy:

- `agent.research` *(Root Span)*
  - `agent.step` *(Planning)*
    - `chat mock-llm-v1` *(LLM Call)*
  - `agent.step` *(Tool Execution)*
    - `tool.execute web_search`
    - `tool.execute document_analyzer`
  - `agent.step` *(Synthesis)*
    - `chat mock-llm-v1` *(LLM Call)*

### Custom Attributes

Each LLM call span includes detailed metadata:
- `gen_ai.operation.name`: `chat`
- `gen_ai.request.model`: `gpt-4o-mini` / `mock-llm-v1`
- `gen_ai.usage.input_tokens`: `450`
- `gen_ai.usage.output_tokens`: `180`
- `tracetwin.cost.estimated_usd`: `0.000315`
- `tracetwin.run.version`: `v1` / `v2` (for A/B testing)

---

## 3. How We Instrumented the Agent

Here is a snippet showing how we set up the OpenTelemetry Tracer and exported metrics to SigNoz:

```python
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

# Initialize Tracer Provider pointing to SigNoz OTel Collector
provider = TracerProvider()
processor = BatchSpanProcessor(OTLPSpanExporter(endpoint="http://otel-collector:4317", insecure=True))
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)

tracer = trace.get_tracer("tracetwin.agent")
```

### Wrapping Agent Steps in Spans

When executing tools or calling LLMs, we wrap the operation in a managed span context:

```python
with tracer.start_as_current_span("tool.execute") as span:
    span.set_attribute("tracetwin.tool.name", "web_search")
    results = execute_web_search(query)
    span.set_attribute("tracetwin.tool.results_count", len(results))
```

### Trace-Correlated Logs

To avoid searching through disconnected console outputs, we injected active trace IDs into standard Python logs:

```python
import logging
from opentelemetry.trace import get_current_span

class TraceIdFilter(logging.Filter):
    def filter(self, record):
        span = get_current_span()
        if span.get_span_context().is_valid:
            record.trace_id = hex(span.get_span_context().trace_id)[2:]
        else:
            record.trace_id = "0"
        return True
```

In SigNoz, clicking on any trace span immediately displays all logs generated during that specific execution window.

---

## 4. Visualizing Telemetry in SigNoz

With telemetry flowing to SigNoz, we built dashboards for four main use cases:

### A. Trace Waterfalls
In **SigNoz → Traces**, filtering by `service.name = tracetwin-research-agent` shows every run as a visual waterfall chart. We can expand any trace to see how long each tool execution took relative to LLM generation time.

### B. Token & Cost Metrics
We track token consumption and estimated dollar costs per run using custom metrics:
- `tracetwin.cost.estimated_usd`
- `tracetwin.tokens.input`
- `tracetwin.tokens.output`

In SigNoz Query Builder, we plotted these metrics to monitor spending trends per model and detect sudden cost spikes.

### C. Version A/B Testing (v1 vs v2)
When updating agent prompts, we tag runs with `tracetwin.run.version = v1` or `v2`. In SigNoz, we set up side-by-side panel comparisons to measure whether v2 improved latency or reduced token count compared to v1.

---

## 5. Running TraceTwin Locally

To run TraceTwin on your local machine:

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Bhavneet-singh/TraceTwin.git
   cd TraceTwin
   ```

2. **Start the stack:**
   ```bash
   docker compose up -d
   ```

3. **Open SigNoz UI:**
   Navigate to `http://localhost:8080` in your browser.

4. **Trigger a research request:**
   ```bash
   curl -X POST http://localhost:8000/research \
     -H "Content-Type: application/json" \
     -d '{"query": "How to observe AI agents with OpenTelemetry and SigNoz?"}'
   ```

5. View the resulting execution trace, token cost, and logs directly in SigNoz!

---

## Conclusion

By standardizing on OpenTelemetry and using SigNoz as the observability backend, TraceTwin turns complex multi-step AI agents into fully transparent, debuggable systems. 

- **GitHub Repository:** [https://github.com/Bhavneet-singh/TraceTwin](https://github.com/Bhavneet-singh/TraceTwin)
