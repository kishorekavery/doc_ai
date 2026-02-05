# from phoenix.otel import register
# from opentelemetry import trace
# from openinference.instrumentation.openai import OpenAIInstrumentor
# from opentelemetry.trace import SpanKind, Status, StatusCode, set_span_in_context
# from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues

# from src.config.settings import COLLECTOR_PROJECT_NAME, COLLECTOR_ENDPOINT

# tracer_provider = register(
#     project_name=COLLECTOR_PROJECT_NAME,
#     batch=True,
#     endpoint=COLLECTOR_ENDPOINT)

# OpenAIInstrumentor().instrument(tracer_provider=tracer_provider)
# tracer = trace.get_tracer("chatbot")
