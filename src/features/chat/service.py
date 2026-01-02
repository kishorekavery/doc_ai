# ================================
# OTEL BOOTSTRAP (MUST BE FIRST)
# ================================
import os
os.environ["OTEL_METRICS_EXPORTER"] = "none"
os.environ["OTEL_LOGS_EXPORTER"] = "none"
os.environ["PHOENIX_API_KEY"] = os.getenv("PHOENIX_API_KEY", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJqdGkiOiJBcGlLZXk6MyJ9.DuMr2DdcS-DhtgWjF8h7slSFE1AN6krBRX8TjxViZPY")

import sys
import pathlib
sys.path.append(str(pathlib.Path(__file__).parent.parent.parent))

# ================================
# STANDARD IMPORTS
# ================================
import ast
import json
import time
import sys
from pathlib import Path
from typing import Optional, List
from itertools import chain
from urllib.parse import urlparse

# ================================
# OPENTELEMETRY + PHOENIX
# ================================
from opentelemetry import trace, metrics
from opentelemetry.metrics import NoOpMeterProvider
from opentelemetry.trace import SpanKind, Status, StatusCode
from opentelemetry.trace import get_current_span,set_span_in_context
from src.config.settings import COLLECTOR_ENDPOINT,COLLECTOR_PROJECT_NAME
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from phoenix.otel import register
from openinference.semconv.trace import (
    SpanAttributes,
    OpenInferenceSpanKindValues,
)
from openinference.instrumentation.openai import OpenAIInstrumentor

metrics.set_meter_provider(NoOpMeterProvider())

# Register Phoenix tracer
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace.export import BatchSpanProcessor

tracer_provider = register(
    endpoint=COLLECTOR_ENDPOINT,
    project_name=COLLECTOR_PROJECT_NAME
)

api_key = os.getenv("PHOENIX_API_KEY")
headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(
    endpoint=COLLECTOR_ENDPOINT,
    headers=headers
)))

trace.set_tracer_provider(tracer_provider)

OpenAIInstrumentor().instrument(
    tracer_provider=tracer_provider,
    enable_http_tracing=False,  
)

tracer = trace.get_tracer(__name__)

# ================================
# PROJECT IMPORTS
# ================================
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.features.llm.llm_service import LLMService
from src.features.retriever.service import search_and_unpack_results
from src.features.chat.experimental.followup import is_followup
from src.features.llm.prompt_template import (
    get_prompt_template,
    INTENT_CLASSIFICATION_PROMPT,
)
from src.config.log import get_logger
from .utils import s3client

# ================================
# GLOBALS
# ================================
llm = LLMService()
logger = get_logger(__name__)
s3_client = s3client()

TEMP_IMAGE_DIR = "/tmp/chatbot_images"
os.makedirs(TEMP_IMAGE_DIR, exist_ok=True)

# ================================
# S3 IMAGE HANDLER
# ================================
def download_s3_image_to_local(s3_uri: str) -> Optional[str]:
    try:
        parsed = urlparse(s3_uri)
        bucket = parsed.netloc
        key = parsed.path.lstrip("/")

        if not bucket or not key:
            return None

        local_path = os.path.join(TEMP_IMAGE_DIR, os.path.basename(key))

        if not os.path.exists(local_path):
            s3_client.download_file(bucket, key, local_path)

        return local_path

    except Exception as e:
        logger.error(f"S3 download failed: {e}")
        return None

# ================================
# INTENT CLASSIFICATION
# ================================

def query_handler(query: str, ctx):
    """
    BUSINESS LOGIC span.
    NOT an LLM span.
    """
    with tracer.start_as_current_span(
        "intent_classification",
        kind=SpanKind.INTERNAL,
        context=ctx,
        attributes={
            SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.CHAIN.value,
            SpanAttributes.INPUT_VALUE: query,
        },
    ) as span:
            prompt = f"{INTENT_CLASSIFICATION_PROMPT}\n\nQuery: {query}\nAnswer:"
            response = llm.openai_invoke(prompt)
            print(response)
            response = json.loads(response)   
            type = response.get("type")
            content = response.get("content")
            span.set_attribute(SpanAttributes.OUTPUT_VALUE, type)
            span.set_attribute(SpanAttributes.OUTPUT_VALUE, content)
            span.set_status(Status(StatusCode.OK))
            return type, content

# ================================
# RETRIEVAL + PROMPT BUILDING
# ================================
async def generate_response_with_text(
    query: str,
    doc_name: str,
    chat_history=None,
    db_name: Optional[str] = None,
    prompt_tag: Optional[str] = None,
    ctx=None,
):
    with tracer.start_as_current_span(
        "retrieval",
        kind=SpanKind.CLIENT,
        context=ctx,
        attributes={
            SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.RETRIEVER.value,
            SpanAttributes.INPUT_VALUE: query,
        },
    ) as span:
        try:
            start_time = time.time()

            history = (
                ast.literal_eval(chat_history)
                if isinstance(chat_history, str)
                else chat_history or []
            )

            search_query = (
                is_followup(history[-3], query)
                if len(history) >= 3
                else query
            )

            span.set_attribute("retrieval.search_query", search_query)

            results = await search_and_unpack_results(
                search_query, doc_name, db_name,span=span,ctx=ctx
            )

            if not results:
                return query, None

            vs = results["vector_search"]
            texts = vs["text"]
            images = vs.get("image_path")

            context = "\n\n".join(texts)

            prompt_template = get_prompt_template(promptTemplate_type=prompt_tag)
            user_prompt = prompt_template.format(
                context=context,
                question=query,
                history=str(history),
            )

            image_paths = None
            if images:
                flat = list(set(chain.from_iterable(images)))
                image_paths = [
                    download_s3_image_to_local(p) for p in flat if p
                ]

            span.set_attribute("retrieval.chunk_count", len(texts))
            span.set_attribute(
                "retrieval.time_seconds",
                time.time() - start_time,
            )

            return user_prompt, image_paths

        except Exception as e:
            span.record_exception(e)
            span.set_status(Status(StatusCode.ERROR, str(e)))
            raise

# ================================
# ROOT CHAT PIPELINE
# ================================
async def process_query(
    query: str,
    doc_name: str,
    chat_history,
    db_name: Optional[str],
    prompt_tag: Optional[str],
):
    """
    IMPORTANT:
    - NOT a SERVER span
    - Phoenix already creates HTTP SERVER span
    """
    
    with tracer.start_span(
        "chat_chain",
        kind=SpanKind.CLIENT,
        attributes={
            SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.CHAIN.value,
            SpanAttributes.INPUT_VALUE: query,
        },
    ) as root_span:
        start_time = time.time()

        try:
            ctx = set_span_in_context(root_span)
            type, content = query_handler(query,ctx)
            root_span.set_attribute("chat.intent", type)

            if type == "domain":
                user_prompt, images = await generate_response_with_text(
                    query=query,
                    doc_name=doc_name,
                    chat_history=chat_history,
                    db_name=db_name,
                    prompt_tag=prompt_tag,
                    ctx=ctx,
                )

                # LLM GENERATION (semantic span)
                with tracer.start_as_current_span(
                    "llm_generation",
                    kind=SpanKind.CLIENT,
                    context=ctx,
                    attributes={
                        SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.LLM.value,
                        SpanAttributes.INPUT_VALUE: user_prompt,
                    },
                ) as llm_span:
                    output: List[str] = []

                    for chunk in llm.openai_stream(
                        prompt=user_prompt,
                        image_paths=images
                    ):
                        output.append(chunk)
                        yield chunk
                    
                    final_reponse = "".join(output)
                    llm_span.set_attribute(
                        SpanAttributes.OUTPUT_VALUE,
                        final_reponse,
                    )
                    llm_span.set_status(Status(StatusCode.OK))  
                root_span.set_attribute("chat.llm_reponse",final_reponse)
                root_span.set_attribute(SpanAttributes.OUTPUT_VALUE,final_reponse)
                root_span.set_status(Status(StatusCode.OK))
            else:
                yield content
                root_span.set_attribute("chat.intent", type)
                root_span.set_attribute(SpanAttributes.OUTPUT_VALUE, content)
                root_span.set_status(Status(StatusCode.OK))

        except Exception as e:
            root_span.record_exception(e)
            root_span.set_status(Status(StatusCode.ERROR, str(e)))
            raise

        finally:
            root_span.end()
            root_span.set_attribute(
                "chat.total_time_seconds",
                time.time() - start_time,
            )
