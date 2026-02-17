#opentelemetry-Phoenix imports
import os
os.environ["OTEL_METRICS_EXPORTER"] = "none"
os.environ["OTEL_LOGS_EXPORTER"] = "none"
os.environ["PHOENIX_API_KEY"] = os.getenv("PHOENIX_API_KEY", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJqdGkiOiJBcGlLZXk6MyJ9.DuMr2DdcS-DhtgWjF8h7slSFE1AN6krBRX8TjxViZPY")

#project imports
import ast
import json
import time
import sys
from pathlib import Path
from typing import Optional, List
from itertools import chain
from urllib.parse import urlparse

#opentelemetry-Phoenix imports
from opentelemetry import trace, metrics
from opentelemetry.metrics import NoOpMeterProvider
from opentelemetry.trace import SpanKind, Status, StatusCode
from opentelemetry.trace import get_current_span,set_span_in_context
from src.config.settings import COLLECTOR_ENDPOINT,COLLECTOR_PROJECT_NAME, COLLECTOR_ENDPOINT_LOCAL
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

#dependencies import
from src.services.llm.llm_service import LLMService
from src.services.retriever.service import search_and_unpack_results
from src.services.chat.experimental.followup import is_followup
from src.services.llm.prompt_factory import PromptFactory,IntentClassification
from src.config.log import get_logger
from src.services.chat.utils import s3client
from src.utils.memory.memory_manager import MemoryManager
from langchain_core.messages import HumanMessage, AIMessage

#globals
llm = LLMService()
prompt_factory = PromptFactory()
memory_manager = MemoryManager()

logger = get_logger(__name__)
s3_client = s3client()

TEMP_IMAGE_DIR = "/tmp/chatbot_images"
os.makedirs(TEMP_IMAGE_DIR, exist_ok=True)

def get_docs_from_s3(
    bucket: str,
    prefix: str,
    expires: int = 3600
):
    """
    Fetch documents from S3 and return named hyperlinks.
    """
    try:
        response = s3_client.list_objects_v2(
            Bucket=bucket,
            Prefix=prefix
        )

        if "Contents" not in response:
            return []

        docs = []

        for obj in response["Contents"]:
            key = obj["Key"]

            # skip folders
            if key.endswith("/"):
                continue

            url = s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": key},
                ExpiresIn=expires,
            )

            name = key.split("/")[-1]

            docs.append({
                "name": name,
                "path": key,
                "url": url,
                "html_link": f'<a href="{url}">{name}</a>',
                "markdown_link": f'[{name}]({url})'
            })

        return docs

    except Exception as e:
        logger.error(f"S3 download failed: {e}")
        return []
    
#s3_image_handler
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

#intent classification
def query_handler(query: str, history: str, ctx):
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
            prompt_template = prompt_factory.build_intent_prompt()
            prompt = prompt_template.format(query=query, history=history)
            response = llm.openai_invoke(prompt)
            print(response)
            response = IntentClassification.parse(response)   
            type = response.type
            content = response.content
            span.set_attribute(SpanAttributes.OUTPUT_VALUE, type)
            span.set_attribute(SpanAttributes.OUTPUT_VALUE, content)
            span.set_status(Status(StatusCode.OK))
            return type, content

#retrieval + prompt building
async def generate_response_with_text(
    query: str,
    doc_name: str,
    chat_history=None,
    db_name: Optional[str] = None,
    prompt_tag: Optional[str] = None,
    ctx=None,
    session_id: Optional[str] = None,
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
            doc_name = vs["doc_name"]
            page_number = vs["page_number"]
            images = vs.get("image_path")

            # context = "\n\n".join(texts)
            # Retrieve long-term memories
            # context = "\n\n".join(texts)
            
            # Retrieve long-term memories (Vector Store)
            current_session = session_id or str(doc_name)
            vector_store = memory_manager.get_vector_store()
            # We filter by session_id to get relevant past interactions from this session (or potentially others if cross-session memory is desired, but let's stick to session for now)
            # Actually, long term memory usually implies cross-session, but for now we index by session_id.
            # Let's search generally or filtered by session. The previous impl filtered by session.
            # search_memories was: WHERE session_id = $1
            results = await vector_store.asimilarity_search(query, k=3, filter={"session_id": current_session})
            memories = [doc.page_content for doc in results]
            
            # Retrieve short-term history (Chat History)
            chat_history_obj = memory_manager.get_chat_history(current_session)
            short_term_messages = await chat_history_obj.get_messages()
            # Format short-term history for prompt (e.g. last 5 pairs)
            short_term_context = "\n".join([f"{m.type}: {m.content}" for m in short_term_messages[-10:]])
            
            memory_context = "\n".join([f"Past Memory: {m}" for m in memories]) if memories else ""
            
            doc_context = "\n\n".join([f"Document_name : {doc_name}\n Page_number : {page_number}\n Text: {text}\n\n" for doc_name, page_number, text in zip(doc_name, page_number, texts)])
            
            full_context_parts = []
            if memory_context: full_context_parts.append(f"Long Term Memory:\n{memory_context}")
            if short_term_context: full_context_parts.append(f"Recent Chat History:\n{short_term_context}")
            full_context_parts.append(f"Retrieved Documents:\n{doc_context}")
            
            context = "\n\n".join(full_context_parts)
            
            prompt_template = prompt_factory.build_main_prompt(template_type=prompt_tag)
            user_prompt = prompt_template.format(
                context=context,
                question=query,
                history=str(history),
            )
            span.set_attribute("retrieval.user_prompt", user_prompt)
            image_paths = None
            if images:
                # Ensure we only iterate over lists and filter out None entries
                valid_image_lists = [img_list for img_list in images if img_list]
                flat = list(set(chain.from_iterable(valid_image_lists)))
                
                # Download images and filter out any failed downloads (None)
                image_paths = []
                for p in flat:
                    if p:
                        local_path = download_s3_image_to_local(p)
                        if local_path:
                            image_paths.append(local_path)
                            
            span.set_attribute(SpanAttributes.OUTPUT_VALUE, context)
            span.set_attribute("retrieval.image_paths", image_paths)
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

#root chat pipeline
async def process_query(
    query: str,
    doc_name: str,
    chat_history,
    db_name: Optional[str],
    prompt_tag: Optional[str],
    session_id: Optional[str] = None,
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
            # Fetch short-term history for intent classification
            current_session = session_id or str(doc_name)
            chat_history_obj = memory_manager.get_chat_history(current_session)
            short_term_messages = await chat_history_obj.get_messages()
            # Format last 5 messages for intent context
            short_term_context = "\n".join([f"{m.type}: {m.content}" for m in short_term_messages[-5:]])

            ctx = set_span_in_context(root_span)
            type, content = query_handler(query, short_term_context, ctx)
            root_span.set_attribute("chat.intent", type)

            if type == "domain":
                user_prompt, images = await generate_response_with_text(
                    query=query,
                    doc_name=doc_name,
                    chat_history=chat_history,
                    db_name=db_name,
                    prompt_tag=prompt_tag,
                    ctx=ctx,
                    session_id=session_id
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
                
                # Save to long-term memory
                # Save to long-term memory (Vector Store) and short-term memory (Chat History)
                current_session = session_id or str(doc_name)
                
                # Save to Chat History
                chat_history_obj = memory_manager.get_chat_history(current_session)
                await chat_history_obj.add_message(HumanMessage(content=query))
                await chat_history_obj.add_message(AIMessage(content=final_reponse))
                
                # Save to Vector Store (Long Term)
                vector_store = memory_manager.get_vector_store()
                await vector_store.aadd_texts(
                    texts=[f"User: {query}\nAI: {final_reponse}"],
                    metadatas=[{"session_id": current_session}]
                )
            else:
                # Save to memory for non-domain interactions as well
                chat_history_obj = memory_manager.get_chat_history(current_session)
                await chat_history_obj.add_message(HumanMessage(content=query))
                await chat_history_obj.add_message(AIMessage(content=content))
                
                # Optional: Save to vector store if we want to retrieve non-domain Q&A later
                vector_store = memory_manager.get_vector_store()
                await vector_store.aadd_texts(
                    texts=[f"User: {query}\nAI: {content}"],
                    metadatas=[{"session_id": current_session}]
                )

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
