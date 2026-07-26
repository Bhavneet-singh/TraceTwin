# TraceTwin SigNoz Dashboard Panels

Use SigNoz **Dashboards → New Dashboard → Add Panel → Query Builder** to create these panels.
Below are the exact queries and configuration for each panel.

---

## Dashboard 1: Agent Performance Overview

### Panel 1.1 — Agent Run Rate
- **Type:** Time series
- **Query Builder:**
  - Data source: Metrics
  - Metric: `tracetwin.agent.runs`
  - Aggregation: Rate
  - Group by: `status`, `run_version`
- **Description:** Runs per minute, split by success/error and version

### Panel 1.2 — Success Rate (%)
- **Type:** Value (Stat)
- **Formula:**
  ```
  sum(rate(tracetwin_agent_runs_total{status="success"}[5m]))
  /
  sum(rate(tracetwin_agent_runs_total[5m])) * 100
  ```
- **Thresholds:** Green > 95%, Yellow > 80%, Red < 80%

### Panel 1.3 — Average Steps per Run
- **Type:** Time series
- **Trace Query:**
  - Filter: `service.name = tracetwin-research-agent`
  - Attribute: `tracetwin.run.steps_completed`
  - Aggregation: avg

### Panel 1.4 — Agent Run Latency (p50 / p95 / p99)
- **Type:** Time series
- **Trace Query:**
  - Filter: `service.name = tracetwin-research-agent`, `gen_ai.operation.name = invoke_agent`
  - Duration aggregation: p50, p95, p99

---

## Dashboard 2: Step-by-Step Breakdown

### Panel 2.1 — Latency by Step Type
- **Type:** Bar chart
- **Metric:** `tracetwin.step.latency`
- **Group by:** `step_type`
- **Aggregation:** p95
- **Shows:** planning vs tool_call vs synthesis vs evaluation latency

### Panel 2.2 — Step Type Distribution
- **Type:** Pie chart
- **Trace filter:** `tracetwin.step.type EXISTS`
- **Group by:** `tracetwin.step.type`

### Panel 2.3 — Tool Invocation Heatmap
- **Type:** Table
- **Metric:** `tracetwin.tool.invocations`
- **Group by:** `tool_name`, `run_version`
- **Columns:** tool_name, count, avg latency, failure rate

### Panel 2.4 — Trace Waterfall (linked)
- **Type:** Traces list
- **Filter:** `service.name = tracetwin-research-agent`
- **Sort:** duration desc
- **Click through:** Full waterfall with nested LLM + tool spans

---

## Dashboard 3: Cost & Efficiency Trends

### Panel 3.1 — Estimated Cost Over Time
- **Type:** Time series (stacked area)
- **Metric:** `tracetwin.cost.estimated_usd`
- **Group by:** `model`, `run_version`

### Panel 3.2 — Token Usage (Input vs Output)
- **Type:** Time series
- **Metrics:**
  - `tracetwin.tokens.input` (blue)
  - `tracetwin.tokens.output` (orange)
- **Group by:** `step_type`

### Panel 3.3 — Cost per Run (avg)
- **Type:** Stat
- **Trace attribute:** `tracetwin.run.total_cost_usd`
- **Aggregation:** avg over 1h

### Panel 3.4 — Context Window Utilization
- **Type:** Gauge
- **Trace attribute:** `tracetwin.context.window.used_pct`
- **Thresholds:** Green < 50%, Yellow < 80%, Red >= 80%

### Panel 3.5 — Token Efficiency (output/input ratio)
- **Type:** Time series
- **Formula:**
  ```
  sum(rate(tracetwin_tokens_output_total[5m]))
  /
  sum(rate(tracetwin_tokens_input_total[5m]))
  ```

---

## Dashboard 4: Model / Prompt Version Comparison

### Panel 4.1 — v1 vs v2 Latency Comparison
- **Type:** Time series
- **Metric:** `tracetwin.llm.latency`
- **Group by:** `run_version`
- **Aggregation:** p95

### Panel 4.2 — v1 vs v2 Cost Comparison
- **Type:** Bar chart
- **Metric:** `tracetwin.cost.estimated_usd`
- **Group by:** `run_version`, `model`

### Panel 4.3 — v1 vs v2 Confidence Scores
- **Type:** Time series
- **Trace attribute:** `tracetwin.decision.confidence`
- **Group by:** `tracetwin.run.version`

### Panel 4.4 — Side-by-Side Trace Comparison
- **Type:** Traces
- **Filter A:** `tracetwin.run.version = v1`
- **Filter B:** `tracetwin.run.version = v2`
- **Use case:** Compare span trees for same query across versions

---

## Correlated Views (Trace → Logs → Metrics)

In SigNoz, open any agent trace and use:

1. **Trace Detail → Spans tab** — Full waterfall: `invoke_agent` → `chat gpt-4o-mini` → `tool.execute web_search`
2. **Trace Detail → Logs tab** — Correlated logs with matching `trace_id`
3. **Trace Detail → Metrics tab** — Metrics emitted during trace window
4. **Exceptions tab** — Any recorded exceptions on error spans

### Useful Trace Filters
```
service.name = 'tracetwin-research-agent'
gen_ai.operation.name = 'invoke_agent'
tracetwin.step.type = 'planning'
tracetwin.run.version = 'v2'
tracetwin.cost.estimated_usd > 0.001
has_error = true
```

---

## Noz / SigNoz MCP Integration

With SigNoz MCP server enabled, ask Noz:

- *"Show me the slowest agent runs in the last hour"*
- *"Why did run abc123 fail?"*
- *"Compare token usage between v1 and v2 runs"*
- *"What's the p95 latency for planning steps?"*
- *"List agent runs with cost above $0.01"*

Enable MCP: https://signoz.io/docs/signoz-mcp-server/
