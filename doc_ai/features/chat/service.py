import os, ast, json, time, asyncio
from urllib.parse import urlparse
from itertools import chain
from typing import Tuple

# --- Internal Imports ---
from doc_ai.features.llm.aws_api import (
    get_bedrock_client, 
    get_logger, 
    stream_vision_converse, 
    s3client, 
    invoke_generative_model
)
from doc_ai.features.llm.open_api import stream_openai, invoke_openai, openai_embedding
from doc_ai.features.retriever.service import search_and_unpack_results
from doc_ai.features.chat.followup import process_queries
from doc_ai.features.llm.prompt_template_v1 import (
    get_prompt_template, 
    get_query_rephrase_template, 
    INTENT_CLASSIFICATION_PROMPT
)

# --- Tracing / OpenTelemetry ---
from phoenix.otel import register
from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode, set_span_in_context
from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues
from openinference.instrumentation.openai import OpenAIInstrumentor

# --- Config ---
from doc_ai.config.settings import COLLECTOR_PROJECT_NAME, MODEL_NAME,COLLECTOR_ENDPOINT

# =================================================================================================
# GLOBALS & BASIC SETUP
# =================================================================================================

log_list = {}
logger = get_logger(__name__)

# Phoenix Tracer Setup
# -----------------------------------------------------------------------------------
from phoenix.otel import register

tracer_provider = register(
    project_name=COLLECTOR_PROJECT_NAME,
    batch=True,
    endpoint="http://localhost:4317",  # gRPC
)


OpenAIInstrumentor().instrument(tracer_provider=tracer_provider)

tracer = trace.get_tracer(__name__)

client = get_bedrock_client()
s3_client = s3client()

TEMP_IMAGE_DIR = "/tmp/chatbot_images"
os.makedirs(TEMP_IMAGE_DIR, exist_ok=True)


# =================================================================================================
# S3 IMAGE HANDLING
# =================================================================================================

def download_s3_image_to_local(s3_uris):
    if isinstance(s3_uris, str):
        s3_uris = [s3_uris]
        return_single = True
    else:
        return_single = False

    local_paths = []

    for uri in s3_uris:
        try:
            parsed = urlparse(str(uri))
            bucket = parsed.netloc
            key = parsed.path.lstrip('/')

            if not bucket or not key:
                logger.error(f"Invalid S3 URI: {uri}")
                local_paths.append(None)
                continue

            file_name = os.path.basename(key)
            local_path = os.path.join(TEMP_IMAGE_DIR, file_name)

            try:
                s3_client.head_object(Bucket=bucket, Key=key)
                if not os.path.exists(local_path):
                    s3_client.download_file(bucket, key, local_path)
                    logger.info(f"Downloaded to: {local_path}")

            except Exception as e:
                logger.error(f"S3 error for {uri}: {e}")
                local_paths.append(None)
                continue

            local_paths.append(local_path if os.path.isfile(local_path) else None)

        except Exception as e:
            logger.error(f"Failed to handle {uri}: {e}")
            local_paths.append(None)

    return local_paths[0] if return_single else local_paths


# =================================================================================================
# RAG + PROMPT PIPELINE
# =================================================================================================

async def generate_response_with_text(query, doc_name, chat_history=None, db_name=None, prompt_tag=None):

    if not chat_history:
        chat_history_process = []
    else:
        chat_history_process = (
            ast.literal_eval(chat_history) 
            if isinstance(chat_history, str) 
            else chat_history
        )
        log_list["chat_history"] = chat_history_process

    if len(chat_history_process) >= 3:
        previous_message = chat_history_process[-3]
        if isinstance(previous_message, dict):
            previous_message = previous_message.get("message", str(previous_message))
        query_merge = process_queries(previous_message, query)
        vec_results = await search_and_unpack_results(query_merge, doc_name, db_name)
    else:
        vec_results = await search_and_unpack_results(query, doc_name, db_name)

    print("\n\n\n\n\n vec_results:", vec_results["vector_search"], "\n\n\n\n\n")

    if vec_results:
        doc_name = vec_results["vector_search"]["doc_name"]
        chunk_number = vec_results["vector_search"]["chunk_number"]
        text = vec_results["vector_search"]["text"]
        image_paths = vec_results["vector_search"]["image_path"]
        similarity = vec_results["vector_search"]["similarity"]
        page_num = vec_results["vector_search"]["page_number"] or None

        print("chunk_number:", chunk_number)

        final_text = "\n\n".join(
            f"Chunk_{i+1} \n\n Doc_name : {doc_name[i]}\nPage: {str(page_num[i])}\nText:\n{str(text[i])}\n\n\n{'-'*80}"
            for i in range(len(text))
        )
        log_list["retrival_text"] = final_text

    else:
        text = None
        image_paths = None

    local_image_path = None

    if image_paths and isinstance(image_paths, list):
        image_paths = list(set(chain.from_iterable(image_paths)))
        image_paths = [p for p in image_paths if p]

    if image_paths:
        local_image_path = [download_s3_image_to_local(p) for p in image_paths]
    else:
        local_image_path = None

    log_list["image_path"] = image_paths

    if text:
        prompt = get_prompt_template(promptTemplate_type=prompt_tag)

        try:
            rephrase_prompt = get_query_rephrase_template(tag=prompt_tag)
            query = await invoke_openai(prompt=rephrase_prompt.format(query=query))
        except Exception as e:
            print("Query rephrase failed:", e)
            query = query

        user_msg = prompt.format(
            context=final_text,
            question=query,
            history=str(chat_history_process)
        )
        log_list["System_prompt_final_answer"] = prompt

    else:
        user_msg = (
            f"""You are an expert assistant answering questions using text.

            Instruction:
            - The text contains multiple chunks and each chunk is separated; answer based on that.
            - Be concise and accurate. Do not use external knowledge strictly.
            - Answer should be brief.
            - If the context is not relevent ask user for loopup query for context relevence.
            - The provided answer would be well structured.
            
            Previous History:
            {chat_history}

            Context:
            {text}

            Query: {query}
            Answer:"""
        )
        log_list["System_prompt_final_answer"] = user_msg
    return user_msg, local_image_path


# =================================================================================================
# INTENT CLASSIFICATION
# =================================================================================================

def query_handler(query):
    system_prompt = INTENT_CLASSIFICATION_PROMPT
    prompt = f"{system_prompt}\n\nQuery: {query}\n\nAnswer:"
    log_list["intent_classification_prompt"] = prompt

    response_raw = invoke_openai(prompt)
    log_list["intent_classification_response"] = response_raw

    print("Raw result:", response_raw)

    try:
        response = ast.literal_eval(response_raw)
    except Exception as e:
        print("JSON parse error in query_handler:", e, "raw:", response_raw)
        return "error", "Invalid LLM response"

    label = response["type"] or response["label"] or "unknown"
    content = response["content"]
    if content is None:
        content = ""

    return label, content


# =================================================================================================
# MAIN PROCESSOR WITH STREAMING
# =================================================================================================

# async def process_query(
#     query,
#     doc_name,
#     chat_history,
#     db_name,
#     prompt_tag
# ):
#     start_time = time.time()

#     # ------------------------------------------------------------------------------
#     # ROOT SPAN
#     # ------------------------------------------------------------------------------
#     parent_span = tracer.start_span("chat_chain", kind=SpanKind.SERVER)
#     parent_span.set_attribute(
#         SpanAttributes.OPENINFERENCE_SPAN_KIND,
#         OpenInferenceSpanKindValues.CHAIN.value
#     )
#     parent_span.set_attribute(SpanAttributes.INPUT_VALUE, query)

#     # Carry context
#     ctx = set_span_in_context(parent_span)

#     try:
#         # normalize chat history
#         chat_history_processed = (
#             ast.literal_eval(chat_history)
#             if isinstance(chat_history, str) else chat_history or []
#         )

#         # ------------------------------------------------------------------------------
#         # Activate parent span
#         # ------------------------------------------------------------------------------
#         with trace.use_span(parent_span, end_on_exit=False):

#             # ==========================================================================
#             # 1. INTENT CLASSIFICATION
#             # ==========================================================================
#             with tracer.start_as_current_span(
#                 "1. intent_classification",
#                 context=ctx,
#                 kind=SpanKind.CLIENT
#             ) as span1:

#                 span1.set_attributes({
#                     SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.LLM.value,
#                     SpanAttributes.LLM_MODEL_NAME: MODEL_NAME,
#                     SpanAttributes.INPUT_VALUE: query,
#                     "info": "Classify query intent"
#                 })

#                 handler, response = query_handler(query)

#                 span1.set_attributes({
#                     SpanAttributes.LLM_PROMPT_TEMPLATE: log_list.get("intent_classification_prompt"),
#                     SpanAttributes.OUTPUT_VALUE: str(log_list.get("intent_classification_response")),
#                 })
#                 span1.set_status(Status(StatusCode.OK))

#             # ==========================================================================
#             # 2. RETRIEVAL (Only for domain queries)
#             # ==========================================================================
#             with tracer.start_as_current_span(
#                 "2. retrieval",
#                 context=ctx,
#                 kind=SpanKind.INTERNAL
#             ) as span2:

#                 span2.set_attributes({
#                     SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.RETRIEVER.value,
#                     SpanAttributes.LLM_MODEL_NAME: MODEL_NAME,
#                     "info": "Retrieve documents from DB + context assembly"
#                 })

#                 if handler == "domain":

#                     start_time_db = time.time()

#                     user_msg, images = await generate_response_with_text(
#                         query,
#                         doc_name,
#                         chat_history,
#                         db_name,
#                         prompt_tag
#                     )

#                     span2.set_attributes({
#                         SpanAttributes.RETRIEVAL_DOCUMENTS: log_list.get("retrival_text"),
#                         SpanAttributes.LLM_INPUT_MESSAGES: log_list.get("image_path"),
#                         "time.db_search_seconds": time.time() - start_time_db,
#                     })
#                     span2.set_status(Status(StatusCode.OK))

#                     # Validate downloaded images
#                     if images:
#                         for img in images:
#                             if not os.path.exists(img):
#                                 logger.error(f"Downloaded file missing: {img}")
#                                 return

#                     logger.info(f"Context-prepared prompt:\n{user_msg}")

#                     # ==========================================================
#                     # 3. LLM GENERATION (Streaming)
#                     # ==========================================================
#                     with tracer.start_as_current_span(
#                         "3. llm_generation",
#                         context=ctx,
#                         kind=SpanKind.CLIENT
#                     ) as span3:

#                         span3.set_attributes({
#                             SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.LLM.value,
#                             "info": "Final LLM generation with RAG"
#                         })

#                         start_gen = time.time()
#                         all_chunks = []

#                         for chunk in stream_openai(
#                             prompt=user_msg,
#                             image_paths=images,
#                             query=query
#                         ):
#                             all_chunks.append(chunk)
#                             yield chunk

#                         final_answer = "".join(all_chunks)

#                         span3.set_attributes({
#                             SpanAttributes.LLM_PROMPT_TEMPLATE: log_list.get("System_prompt_final_answer"),
#                             SpanAttributes.OUTPUT_VALUE: final_answer,
#                             "generation.time_seconds": time.time() - start_gen
#                         })
#                         span3.set_status(Status(StatusCode.OK))

#                         logger.info(f"Final response: {final_answer}")

#                 # ==========================================================================
#                 # 4. NON-DOMAIN (direct intent response)
#                 # ==========================================================================
#                 else:
#                     with tracer.start_as_current_span(
#                         "4. response",
#                         context=ctx,
#                         kind=SpanKind.SERVER
#                     ) as span4:

#                         span4.set_attributes({
#                             SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.LLM.value,
#                             SpanAttributes.OUTPUT_VALUE: response,
#                             "info": "Non-domain response"
#                         })

#                         logger.info(f"Final response: {response}")
#                         yield response

#                         span4.set_status(Status(StatusCode.OK))

#         # attach output at root
#         parent_span.set_attribute(SpanAttributes.OUTPUT_VALUE, str(response))
#         parent_span.set_status(Status(StatusCode.OK))

#     except Exception as e:
#         parent_span.record_exception(e)
#         parent_span.set_status(Status(StatusCode.ERROR, description=str(e)))
#         raise

#     finally:
#         parent_span.end()
#         print("Async pipeline completed in", time.time() - start_time, "seconds")

async def process_query(
    query,
    doc_name,
    chat_history,
    db_name,
    prompt_tag
):
    start_time = time.time()

    spans = []

    parent_span = tracer.start_span("chat_chain", kind=SpanKind.SERVER)
    spans.append(parent_span)
    parent_span.set_attribute(
        SpanAttributes.OPENINFERENCE_SPAN_KIND,
        OpenInferenceSpanKindValues.CHAIN.value
    )
    parent_span.set_attribute(SpanAttributes.INPUT_VALUE, query)

    ctx = set_span_in_context(parent_span)

    try:
        chat_history_processed = (
            ast.literal_eval(chat_history)
            if isinstance(chat_history, str) else chat_history or []
        )

        # 1. Intent classification span
        span1 = tracer.start_span(
            "1. intent_classification",
            context=ctx,
            kind=SpanKind.CLIENT,
        )
        spans.append(span1)
        span1.set_attribute(
            SpanAttributes.OPENINFERENCE_SPAN_KIND,
            OpenInferenceSpanKindValues.LLM.value
        )
        span1.set_attribute(SpanAttributes.LLM_MODEL_NAME, MODEL_NAME)
        span1.set_attribute(SpanAttributes.INPUT_VALUE, query)
        span1.set_attribute("info", "Classify query intent")

    
        handler, response = query_handler(query)

        time.sleep(0.2)
        span1.set_attribute(
            SpanAttributes.LLM_PROMPT_TEMPLATE,
            log_list.get("intent_classification_prompt")
        )
        time.sleep(0.2)
        span1.set_attribute(
            SpanAttributes.OUTPUT_VALUE,
            str(log_list.get("intent_classification_response"))
        )
        span1.set_status(Status(StatusCode.OK))

        # 2. Retrieval span
        span2 = tracer.start_span(
            "2. retrieval",
            context=ctx,
            kind=SpanKind.INTERNAL,
        )
        spans.append(span2)
        span2.set_attribute(
            SpanAttributes.OPENINFERENCE_SPAN_KIND,
            OpenInferenceSpanKindValues.RETRIEVER.value
        )
        span2.set_attribute(SpanAttributes.LLM_MODEL_NAME, MODEL_NAME)
        span2.set_attribute(
            "info",
            "Retrieve documents from DB + context assembly"
        )

        if handler == "domain":
            start_time_db = time.time()
            user_msg, images = await generate_response_with_text(
                query, doc_name, chat_history, db_name, prompt_tag
            )
            time.sleep(0.2)
            span2.set_attribute(
                SpanAttributes.RETRIEVAL_DOCUMENTS,
                log_list.get("retrival_text")
            )
            time.sleep(0.2)
            span2.set_attribute(
                SpanAttributes.LLM_INPUT_MESSAGES,
                log_list.get("image_path")
            )
            span2.set_attribute(
                "time.db_search_seconds",
                time.time() - start_time_db
            )
            span2.set_status(Status(StatusCode.OK))

            if images:
                for img in images:
                    if not os.path.exists(img):
                        logger.error(f"Downloaded file missing: {img}")
                        raise RuntimeError(f"Missing image: {img}")

            logger.info(f"Context-prepared prompt:\n{user_msg}")

            # 3. LLM generation span
            span3 = tracer.start_span(
                "3. llm_generation",
                context=ctx,
                kind=SpanKind.CLIENT,
            )
            spans.append(span3)
            span3.set_attribute(
                SpanAttributes.OPENINFERENCE_SPAN_KIND,
                OpenInferenceSpanKindValues.LLM.value
            )
            span3.set_attribute("info", "Final LLM generation with RAG")

            start_gen = time.time()
            all_chunks = []

            for chunk in stream_openai(
                prompt=user_msg,
                image_paths=images,
                query=query
            ):
                all_chunks.append(chunk)
                yield chunk

            final_answer = "".join(all_chunks)
            time.sleep(0.2)
            span3.set_attribute(
                SpanAttributes.LLM_PROMPT_TEMPLATE,
                log_list.get("System_prompt_final_answer")
            )
            time.sleep(0.2)
            span3.set_attribute(
                SpanAttributes.OUTPUT_VALUE,
                final_answer
            )
            span3.set_attribute(
                "generation.time_seconds",
                time.time() - start_gen
            )
            span3.set_status(Status(StatusCode.OK))

            logger.info(f"Final response: {final_answer}")

        else:
            # Non-domain response span
            span4 = tracer.start_span(
                "4. response",
                context=ctx,
                kind=SpanKind.SERVER,
            )
            spans.append(span4)
            span4.set_attribute(
                SpanAttributes.OPENINFERENCE_SPAN_KIND,
                OpenInferenceSpanKindValues.LLM.value
            )
            time.sleep(0.2)
            span4.set_attribute(SpanAttributes.OUTPUT_VALUE, response)
            span4.set_attribute("info", "Non-domain response")

            logger.info(f"Final response: {response}")
            yield response
            span4.set_status(Status(StatusCode.OK))

        parent_span.set_attribute(SpanAttributes.OUTPUT_VALUE, str(response))

    except Exception as e:
        current = trace.get_current_span() or parent_span
        current.record_exception(e)
        current.set_status(Status(StatusCode.ERROR, description=str(e)))
        raise

    finally:
        for span in reversed(spans):
            try:
                span.end()
            except Exception:
                pass

        print("Async pipeline completed in", time.time() - start_time, "seconds")

