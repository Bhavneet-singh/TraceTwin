"""
OpenTelemetry SDK bootstrap for SigNoz.

Initializes:
- TracerProvider with OTLP gRPC export
- MeterProvider with custom agent metrics
- LoggerProvider with OTLP log export (correlated with traces)
- Auto-instrumentation for FastAPI and httpx
"""

from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

if TYPE_CHECKING:
    from observability.instrumentations.metrics import AgentMetrics

_logger = logging.getLogger(__name__)

_agent_metrics: AgentMetrics | None = None


def _build_resource() -> Resource:
    """Merge default resource detectors with TraceTwin-specific attributes."""
    service_name = os.getenv("OTEL_SERVICE_NAME", "tracetwin-research-agent")
    extra_attrs = os.getenv("OTEL_RESOURCE_ATTRIBUTES", "")
    attributes: dict[str, str] = {
        "service.name": service_name,
        "service.version": "1.0.0",
        "service.instance.id": os.getenv("HOSTNAME", "local"),
    }
    for pair in extra_attrs.split(","):
        if "=" in pair:
            key, value = pair.split("=", 1)
            attributes[key.strip()] = value.strip()

    return Resource.create(attributes)


def init_observability() -> None:
    """
    Configure OpenTelemetry exporters targeting SigNoz OTLP endpoint.

    SigNoz ingests on:
    - gRPC: port 4317 (traces, metrics, logs)
    - HTTP: port 4318
    """
    global _agent_metrics

    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
    resource = _build_resource()

    # --- Traces ---
    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, insecure=True))
    )
    trace.set_tracer_provider(tracer_provider)

    # --- Metrics ---
    metric_reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=endpoint, insecure=True),
        export_interval_millis=10_000,
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)

    # --- Logs (correlated with trace context) ---
    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(OTLPLogExporter(endpoint=endpoint, insecure=True))
    )

    # Bridge Python logging → OTel logs
    handler = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)
    logging.getLogger().addHandler(handler)
    LoggingInstrumentor().instrument(set_logging_format=True)

    # --- Custom agent metrics ---
    from observability.instrumentations.metrics import AgentMetrics

    _agent_metrics = AgentMetrics(meter=metrics.get_meter("tracetwin.agent", "1.0.0"))

    _logger.info(
        "TraceTwin observability initialized",
        extra={
            "otel.endpoint": endpoint,
            "service.name": resource.attributes.get("service.name"),
        },
    )


def get_agent_metrics() -> AgentMetrics:
    """Return initialized custom metrics (raises if not initialized)."""
    if _agent_metrics is None:
        raise RuntimeError("Observability not initialized. Call init_observability() first.")
    return _agent_metrics


def shutdown_observability() -> None:
    """Flush pending telemetry on shutdown."""
    trace_provider = trace.get_tracer_provider()
    if hasattr(trace_provider, "shutdown"):
        trace_provider.shutdown()

    meter_provider = metrics.get_meter_provider()
    if hasattr(meter_provider, "shutdown"):
        meter_provider.shutdown()

    _logger.info("TraceTwin observability shut down")
