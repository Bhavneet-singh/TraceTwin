"""
TraceTwin Streamlit UI — lightweight wrapper linking to SigNoz views.

Run: streamlit run streamlit/app.py
"""

from __future__ import annotations

import os

import httpx
import streamlit as st

API_URL = os.getenv("TRACETWIN_API_URL", "http://localhost:8000")
SIGNOZ_URL = os.getenv("SIGNOZ_UI_URL", "http://localhost:8080")

st.set_page_config(
    page_title="TraceTwin — AI Agent Observability",
    page_icon="🔭",
    layout="wide",
)

st.title("🔭 TraceTwin")
st.caption("AI Agent Observability powered by SigNoz + OpenTelemetry")

col1, col2 = st.columns([2, 1])

with col1:
    query = st.text_area(
        "Research Query",
        value="How to observe AI agents with OpenTelemetry?",
        height=100,
    )
    run_version = st.selectbox("Run Version (for A/B comparison in SigNoz)", ["v1", "v2"])
    compare_mode = st.checkbox("Run v1 vs v2 comparison")

with col2:
    st.markdown("### SigNoz Links")
    st.markdown(f"- [SigNoz Dashboard]({SIGNOZ_URL})")
    st.markdown(f"- [Traces]({SIGNOZ_URL}/traces)")
    st.markdown(f"- [Metrics]({SIGNOZ_URL}/metrics)")
    st.markdown(f"- [Logs]({SIGNOZ_URL}/logs)")
    st.markdown(f"- [Dashboards]({SIGNOZ_URL}/dashboard")

if st.button("🚀 Run Research Agent", type="primary", use_container_width=True):
    with st.spinner("Agent running — traces flowing to SigNoz..."):
        try:
            endpoint = "/research/compare" if compare_mode else "/research"
            payload = {"query": query, "run_version": run_version}

            with httpx.Client(timeout=120.0) as client:
                resp = client.post(f"{API_URL}{endpoint}", json=payload)
                resp.raise_for_status()
                data = resp.json()

            if compare_mode:
                st.success("Comparison complete! Check SigNoz for v1 vs v2 traces.")
                for version, result in data["comparison"].items():
                    with st.expander(f"Version {version}"):
                        st.json(result)
                        st.markdown(f"[View trace in SigNoz]({result['signoz_trace_url']})")
            else:
                st.success(f"Done! Confidence: {data['confidence']:.0%}")
                st.markdown("### Answer")
                st.markdown(data["answer"])
                st.markdown("### Observability")
                metrics_cols = st.columns(4)
                metrics_cols[0].metric("Tokens", data["total_tokens"])
                metrics_cols[1].metric("Cost (USD)", f"${data['total_cost_usd']:.6f}")
                metrics_cols[2].metric("Steps", data["steps_completed"])
                metrics_cols[3].metric("Confidence", f"{data['confidence']:.0%}")
                st.markdown(f"**Trace ID:** `{data['trace_id']}`")
                st.markdown(f"[🔗 View full trace in SigNoz]({data['signoz_trace_url']})")

        except httpx.ConnectError:
            st.error(f"Cannot connect to agent at {API_URL}. Is it running?")
        except Exception as exc:
            st.error(f"Error: {exc}")

st.divider()
st.markdown("### What to explore in SigNoz")
st.markdown(
    """
    1. **Traces** → Filter `service.name = tracetwin-research-agent` → Click any trace to see nested spans
    2. **Metrics** → Query `tracetwin.cost.estimated_usd` or `tracetwin.tokens.input`
    3. **Logs** → Click "Logs" tab on any trace for correlated log entries
    4. **Dashboards** → Import panels from `dashboards/` folder
    5. **Alerts** → Configure rules from `alerts/alert_rules.yaml`
    6. **Noz AI** → Ask: *"Why did the last agent run cost more than average?"*
    """
)
