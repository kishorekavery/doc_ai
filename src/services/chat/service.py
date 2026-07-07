from .tracing import configure_tracing

configure_tracing()

import json
import time
from typing import List, Optional

from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode, set_span_in_context
from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues

from src.config import (
    get_logger,
    GUARDRAILS_ENABLED,
    QUERY_REPHRASE_ENABLED,
    SCHEMA,
    INTENT_CLASS_MODEL,
    QUERY_REPHRASE_MODEL,
    FINAL_CHAT_MODEL,
)
from src.services.llm import LLMService, PromptFactory, IntentClassification
from src.services.retriever import search_and_unpack_results
from .utils import S3DocumentStore
from src.db import get_db_pool

tracer = trace.get_tracer(__name__)
logger = get_logger(__name__)



FOLLOWUP_WORDS = {
    "yes", "ok", "continue", "more", "tell me more",
    "again", "why", "how"
}
PRONOUN_WORDS = {"it", "that", "this", "those", "they", "them"}

def _is_followup(query: str) -> bool:
    import re
    text = query.lower()
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text)
    q = text.strip()
    if q in FOLLOWUP_WORDS:
        return True

    tokens = q.split()
    if any(t in PRONOUN_WORDS for t in tokens):
        return True

    if len(tokens) <= 3:
        return True

    return False


class ChatService:
    """RAG chat pipeline: query rewrite → retrieval → prompt build → streamed LLM generation."""

    def __init__(self, llm=None, prompt_factory=None, s3_store=None):
        self.llm = llm or LLMService()
        self.prompt_factory = prompt_factory or PromptFactory()
        self.s3 = s3_store or S3DocumentStore()

    async def generate_response_with_text(
        self,
        search_query: str,
        original_query: str,
        doc_name: str,
        chat_history: Optional[List[dict]] = None,
        db_name: Optional[str] = None,
        prompt_tag: Optional[str] = None,
    ):
        """Retrieve context for the query and build the user prompt + image list."""
        with tracer.start_as_current_span(
            "retrieval",
            kind=SpanKind.CLIENT,
            attributes={
                SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.RETRIEVER.value,
                SpanAttributes.INPUT_VALUE: search_query,
            },
        ) as span:
            try:
                start_time = time.time()
                span.set_attribute("retrieval.search_query", search_query)

                results = await search_and_unpack_results(
                    search_query, doc_name, db_name, span=span
                )

                if not results or not results["vector_search"]["text"]:
                    return None

                vs = results["vector_search"]
                res_texts = vs["text"]
                res_doc_names = vs["doc_name"]
                res_page_numbers = vs["page_number"]
                res_chunk_numbers = vs.get("chunk_number", [])
                res_content_types = vs.get("content_type", [])
                res_topic_keywords = vs.get("topic_keywords", [])
                res_json_tables = vs.get("json_table", [])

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

                user_msgs = [m["content"] for m in chat_history if m.get("role") in ("user", "human")] if chat_history else []
                history_context = "\n".join(f"- {msg}" for msg in user_msgs) if user_msgs else "None"

                user_prompt = prompt_template.format(
                    text_context=text_context,
                    table_context=table_context,
                    question=original_query,
                    history=history_context,
                )
                span.set_attribute("retrieval.user_prompt", user_prompt)

                # OpenInference specific retrieval attributes
                # span.set_attribute(SpanAttributes.RETRIEVAL_DOCUMENTS, ...) can be complex JSON, so we use string
                span.set_attribute(SpanAttributes.OUTPUT_VALUE, full_context)
                
                # Store the documents in the flat OpenInference semconv format
                for i in range(len(res_texts)):
                    span.set_attribute(f"retrieval.documents.{i}.document.content", res_texts[i])
                    span.set_attribute(f"retrieval.documents.{i}.document.metadata", json.dumps({
                        "doc_name": res_doc_names[i],
                        "page": res_page_numbers[i],
                        "chunk_number": res_chunk_numbers[i] if i < len(res_chunk_numbers) else "?"
                    }))
                
                span.set_attribute("retrieval.chunk_count", len(res_texts))
                span.set_attribute(
                    "retrieval.time_seconds",
                    time.time() - start_time,
                )

                return user_prompt

            except Exception as e:
                span.record_exception(e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                raise

    async def _classify_intent(self, query: str, chat_history: Optional[List[dict]] = None) -> IntentClassification:
        """Helper function to classify if a query is in-domain using few-shot LLM examples."""
        with tracer.start_as_current_span(
            "intent_classification",
            kind=SpanKind.INTERNAL,
            attributes={
                SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.CHAIN.value,
                SpanAttributes.INPUT_VALUE: query,
            }
        ) as intent_span:
            intent_prompt_template = self.prompt_factory.build_intent_prompt()
            user_questions = [m["content"] for m in chat_history if m.get("role") in ("user", "human")] if chat_history else []
            prev_qs = user_questions[-2:]
            history_text = "\n".join(prev_qs) if prev_qs else "None"
            prompt = intent_prompt_template.format(question=query, history=history_text)
            logger.info(f"Intent Prompt: {prompt}")
            response = self.llm.bedrock_invoke(prompt, model_id=INTENT_CLASS_MODEL)
            intent_res = IntentClassification.parse(response)
            intent_span.set_attribute("intent.type", intent_res.type)
            intent_span.set_attribute(SpanAttributes.OUTPUT_VALUE, str(intent_res))
            return intent_res

    async def process_query(
        self,
        query: str,
        doc_name: str,
        chat_history: Optional[List[dict]],
        db_name: Optional[str],
        prompt_tag: Optional[str],
    ):
        """
        Root chat pipeline.
        """
        root_span = trace.get_current_span()
        start_time = time.time()

        if GUARDRAILS_ENABLED:
            try:
                from src.utils.guardrails.wrapper import GuardrailsManager
                guard_mgr = GuardrailsManager()
                guard_check = await guard_mgr.generate_response([{"role": "user", "content": query}])
                # Simple heuristic to detect a guardrail block
                if "I cannot" in guard_check or "sorry" in guard_check.lower():
                    yield guard_check
                    root_span.set_attribute("chat.llm_reponse", guard_check)
                    root_span.set_status(Status(StatusCode.OK))
                    return
            except Exception as e:
                logger.warning(f"Guardrail check failed: {e}")

        try:
            intent_res = await self._classify_intent(query, chat_history)
            logger.info(f"Intent Classification Result: {intent_res}")

            if intent_res.type in ("non_domain", "greeting"):
                fallback_msg = intent_res.content or "I can only answer questions related to industrial maintenance and troubleshooting. Please rephrase your query."
                yield fallback_msg
                root_span.set_attribute("chat.llm_reponse", fallback_msg)
                root_span.set_attribute(SpanAttributes.OUTPUT_VALUE, fallback_msg)
                root_span.set_status(Status(StatusCode.OK))
                return

            search_query = query
            if QUERY_REPHRASE_ENABLED:
                with tracer.start_as_current_span(
                    "query_rewrite",
                    kind=SpanKind.INTERNAL,
                    attributes={
                        SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.CHAIN.value,
                        SpanAttributes.INPUT_VALUE: query,
                    }
                ) as rewrite_span:
                    if _is_followup(query):
                        user_questions = [m["content"] for m in chat_history if m.get("role") in ("user", "human")] if chat_history else []
                        prev_qs = user_questions[-2:]
                        if prev_qs:
                            history_text = "\n".join(prev_qs)
                            prompt_template = self.prompt_factory.build_query_rephrase_prompt(prompt_tag or "troubleshooting")
                            prompt = prompt_template.format(query=query, history=history_text)
                            new_query = self.llm.bedrock_invoke(prompt, model_id=QUERY_REPHRASE_MODEL)
                            if new_query and not new_query.startswith("[ERROR]"):
                                search_query = new_query
                    rewrite_span.set_attribute(SpanAttributes.OUTPUT_VALUE, search_query)

            user_prompt = await self.generate_response_with_text(
                search_query=search_query,
                original_query=query,
                doc_name=doc_name,
                chat_history=chat_history,
                db_name=db_name,
                prompt_tag=prompt_tag,
            )

            if user_prompt is None:
                user_msgs = [m["content"] for m in chat_history if m.get("role") in ("user", "human")] if chat_history else []
                history_context = "\n".join(f"- {msg}" for msg in user_msgs) if user_msgs else "None"
                prompt_template = self.prompt_factory.build_main_prompt(template_type=prompt_tag)
                user_prompt = prompt_template.format(
                    text_context="No document context available.",
                    table_context="",
                    question=query,
                    history=history_context,
                )

            with tracer.start_as_current_span(
                "final_generation",
                kind=SpanKind.INTERNAL,
                attributes={
                    SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.CHAIN.value,
                    SpanAttributes.INPUT_VALUE: user_prompt,
                }
            ) as gen_span:
                output: List[str] = []

                for chunk in self.llm.bedrock_stream(
                    prompt=user_prompt,
                    model_id=FINAL_CHAT_MODEL
                ):
                    output.append(chunk)
                    yield chunk

                final_reponse = "".join(output)
                gen_span.set_attribute(SpanAttributes.OUTPUT_VALUE, final_reponse)

            root_span.set_attribute("chat.llm_reponse", final_reponse)
            root_span.set_attribute(SpanAttributes.OUTPUT_VALUE, final_reponse)
            root_span.set_status(Status(StatusCode.OK))

        except Exception as e:
            root_span.record_exception(e)
            root_span.set_status(Status(StatusCode.ERROR, str(e)))
            raise

        finally:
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
    chat_history: Optional[List[dict]],
    db_name: Optional[str],
    prompt_tag: Optional[str],
):
    async for chunk in chat_service.process_query(query, doc_name, chat_history, db_name, prompt_tag):
        yield chunk


def get_docs_from_s3(bucket: str, prefix: str, expires: int = 3600):
    return chat_service.s3.get_docs(bucket, prefix, expires)
