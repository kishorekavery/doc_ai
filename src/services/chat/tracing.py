import os

# Disable metrics/logs exporters before OpenTelemetry initializes — Phoenix only accepts traces
os.environ["OTEL_METRICS_EXPORTER"] = "none"
os.environ["OTEL_LOGS_EXPORTER"] = "none"

from opentelemetry import metrics, trace
from opentelemetry.metrics import NoOpMeterProvider
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from openinference.instrumentation.openai import OpenAIInstrumentor

from src.config.settings import COLLECTOR_ENDPOINT, COLLECTOR_PROJECT_NAME


def configure_tracing() -> None:
    """
    Register the OTLP tracer provider and instrument the OpenAI client.

    Uses the standard OpenTelemetry SDK directly (bypassing phoenix.otel.register
    to avoid import crashes).
    """
    metrics.set_meter_provider(NoOpMeterProvider())

    tracer_provider = TracerProvider(
        resource=Resource.create({"service.name": COLLECTOR_PROJECT_NAME})
    )

    api_key = os.getenv("PHOENIX_API_KEY")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    tracer_provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=COLLECTOR_ENDPOINT, headers=headers))
    )
    trace.set_tracer_provider(tracer_provider)

    OpenAIInstrumentor().instrument(
        tracer_provider=tracer_provider,
        enable_http_tracing=False,
    )
