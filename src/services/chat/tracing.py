import os
import contextvars

# Disable metrics/logs exporters before OpenTelemetry initializes — Phoenix only accepts traces
os.environ["OTEL_METRICS_EXPORTER"] = "none"
os.environ["OTEL_LOGS_EXPORTER"] = "none"

from opentelemetry import metrics, trace
from opentelemetry.metrics import NoOpMeterProvider
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider, SpanProcessor
from opentelemetry.sdk.trace.export import BatchSpanProcessor


from src.config import COLLECTOR_ENDPOINT, COLLECTOR_PROJECT_NAME

# Context variable to store the database name for the current request
current_db_var = contextvars.ContextVar("current_db", default=None)


class DynamicProjectProcessor(SpanProcessor):
    """
    OTel SpanProcessor that dynamically intercepts ending spans and overrides their
    resource attributes to route them to the current client's Phoenix project.
    """
    def on_start(self, span, parent_context=None):
        pass

    def on_end(self, span):
        db_name = current_db_var.get()
        from src.config import get_logger
        logger = get_logger(__name__)
        logger.info(f"DEBUG TRACING: on_end called for span {span.name} with db_name={db_name}")
        if db_name:
            # Overwrite the project name resource attributes dynamically.
            # Phoenix expects "openinference.project.name" (from OpenInference semantic conventions).
            dynamic_resource = Resource.create({
                "openinference.project.name": db_name,
                "project.name": db_name
            })
            span._resource = span.resource.merge(dynamic_resource)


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

    # 1. Add DynamicProjectProcessor FIRST so it runs before the exporter
    tracer_provider.add_span_processor(DynamicProjectProcessor())

    tracer_provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=COLLECTOR_ENDPOINT, headers=headers))
    )
    trace.set_tracer_provider(tracer_provider)
