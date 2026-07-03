from .tracing import configure_tracing

configure_tracing()

import json
import time
from itertools import chain
from typing import List, Optional

from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode, set_span_in_context
from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues

from src.config import get_logger
from src.services.llm import LLMService, PromptFactory, IntentClassification
from src.services.retriever import search_and_unpack_results
from .utils import S3DocumentStore

tracer = trace.get_tracer(__name__)
logger = get_logger(__name__)


class ChatService:
    """RAG chat pipeline: query rewrite → retrieval → prompt build → streamed LLM generation."""

    def __init__(self, llm=None, prompt_factory=None, s3_store=None):
        self.llm = llm or LLMService()
        self.prompt_factory = prompt_factory or PromptFactory()
        self.s3 = s3_store or S3DocumentStore()

    async def generate_response_with_text(
        self,
        query: str,
        doc_name: str,
        memory=None,
        db_name: Optional[str] = None,
        prompt_tag: Optional[str] = None,
        ctx=None,
    ):
        """Retrieve context for the query and build the user prompt + image list."""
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

                search_query = await memory.rewrite_query(query) if memory else query

                span.set_attribute("retrieval.search_query", search_query)

                results = await search_and_unpack_results(
                    search_query, doc_name, db_name, span=span, ctx=ctx
                )

                if not results or not results["vector_search"]["text"]:
                    return None, None

                vs = results["vector_search"]
                res_texts = vs["text"]
                res_doc_names = vs["doc_name"]
                res_page_numbers = vs["page_number"]
                res_chunk_numbers = vs.get("chunk_number", [])
                res_content_types = vs.get("content_type", [])
                res_topic_keywords = vs.get("topic_keywords", [])
                res_json_tables = vs.get("json_table", [])
                images = vs.get("image_path")

                text_context_chunks = []
                table_context_chunks = []

                for i in range(len(res_texts)):
                    dn = res_doc_names[i]
                    pn = res_page_numbers[i]
                    cn = res_chunk_numbers[i] if i < len(res_chunk_numbers) else "?"
                    txt = res_texts[i]

                    c_type = res_content_types[i] if i < len(res_content_types) else "text"
                    t_keywords = res_topic_keywords[i] if i < len(res_topic_keywords) else "[]"

                    try:
                        kw_list = json.loads(t_keywords) if isinstance(t_keywords, str) else t_keywords
                        kw_str = ", ".join(kw_list) if kw_list else ""
                    except Exception:
                        kw_str = ""

                    # Extract chapter and section from json_table metadata
                    chapter_str = ""
                    section_str = ""
                    meta_json = res_json_tables[i] if i < len(res_json_tables) else None
                    if meta_json:
                        try:
                            meta = json.loads(meta_json) if isinstance(meta_json, str) else meta_json
                            if isinstance(meta, dict):
                                chapter_str = meta.get("chapter", "")
                                section_str = meta.get("section", "")
                        except Exception:
                            pass

                    header_parts = [f"Type: {c_type}", f"Page: {pn}", f"Chunk #: {cn}"]
                    if chapter_str:
                        header_parts.append(f"Chapter: {chapter_str}")
                    if section_str:
                        header_parts.append(f"Section: {section_str}")

                    header = f"--- Chunk {i+1} ({' | '.join(header_parts)}) ---"
                    keyword_line = f"\nKeywords: {kw_str}" if kw_str else ""

                    chunk_text = f"{header}{keyword_line}\nContent:\n{txt}\n"

                    if c_type == "table":
                        table_context_chunks.append(chunk_text)
                    else:
                        text_context_chunks.append(chunk_text)

                text_context = "\n".join(text_context_chunks)
                table_context = "\n".join(table_context_chunks)

                # Full string kept for the span output attribute
                full_context = text_context + "\n" + table_context

                prompt_template = self.prompt_factory.build_main_prompt(template_type=prompt_tag)

                history_context = await memory.build_context(query) if memory else ""

                user_prompt = prompt_template.format(
                    text_context=text_context,
                    table_context=table_context,
                    question=query,
                    history=history_context,
                )
                span.set_attribute("retrieval.user_prompt", user_prompt)

                image_paths = None
                if images:
                    # Only iterate over lists and filter out None entries
                    valid_image_lists = [img_list for img_list in images if img_list]
                    flat = list(set(chain.from_iterable(valid_image_lists)))

                    # Download images and filter out any failed downloads (None)
                    image_paths = []
                    for p in flat:
                        if p:
                            local_path = self.s3.download_image(p)
                            if local_path:
                                image_paths.append(local_path)

                span.set_attribute(SpanAttributes.OUTPUT_VALUE, full_context)
                span.set_attribute("retrieval.image_paths", image_paths)
                span.set_attribute("retrieval.chunk_count", len(res_texts))
                span.set_attribute(
                    "retrieval.time_seconds",
                    time.time() - start_time,
                )

                return user_prompt, image_paths

            except Exception as e:
                span.record_exception(e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                raise

    async def process_query(
        self,
        query: str,
        doc_name: str,
        memory,
        db_name: Optional[str],
        prompt_tag: Optional[str],
    ):
        """
        Root chat pipeline.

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

                user_prompt, images = await self.generate_response_with_text(
                    query=query,
                    doc_name=doc_name,
                    memory=memory,
                    db_name=db_name,
                    prompt_tag=prompt_tag,
                    ctx=ctx,
                )

                if user_prompt is None:
                    with tracer.start_as_current_span("intent_classification") as intent_span:
                        intent_prompt_template = self.prompt_factory.build_intent_prompt()
                        history_context = await memory.build_context(query) if memory else ""
                        prompt = intent_prompt_template.format(question=query, history=history_context)
                        response = self.llm.openai_invoke(prompt)
                        intent_res = IntentClassification.parse(response)
                        intent_span.set_attribute("intent.type", intent_res.type)

                    if intent_res.type == "domain":
                        fallback_msg = "I'm sorry, but I couldn't find any relevant information in the provided documents to answer your question."
                        yield fallback_msg
                        root_span.set_attribute("chat.llm_reponse", fallback_msg)
                        root_span.set_attribute(SpanAttributes.OUTPUT_VALUE, fallback_msg)
                        root_span.set_status(Status(StatusCode.OK))
                        return
                    else:
                        history_context = await memory.build_context(query) if memory else ""
                        prompt_template = self.prompt_factory.build_main_prompt(template_type=prompt_tag)
                        user_prompt = prompt_template.format(
                            text_context="No document context available.",
                            table_context="",
                            question=query,
                            history=history_context,
                        )
                        images = None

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

                    for chunk in self.llm.openai_stream(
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
                root_span.set_attribute("chat.llm_reponse", final_reponse)
                root_span.set_attribute(SpanAttributes.OUTPUT_VALUE, final_reponse)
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


chat_service = ChatService()


async def generate_response_with_text(*args, **kwargs):
    return await chat_service.generate_response_with_text(*args, **kwargs)


async def process_query(
    query: str,
    doc_name: str,
    memory,
    db_name: Optional[str],
    prompt_tag: Optional[str],
):
    async for chunk in chat_service.process_query(query, doc_name, memory, db_name, prompt_tag):
        yield chunk


def get_docs_from_s3(bucket: str, prefix: str, expires: int = 3600):
    return chat_service.s3.get_docs(bucket, prefix, expires)


def download_s3_image_to_local(s3_uri: str) -> Optional[str]:
    return chat_service.s3.download_image(s3_uri)
