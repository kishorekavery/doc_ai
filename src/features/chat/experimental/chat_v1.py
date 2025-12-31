# import os,ast
# from urllib.parse import urlparse
# from itertools import chain
# # import shutil
# from src.features.llm.aws_api import get_bedrock_client, get_logger, stream_vision_converse, s3client, invoke_generative_model
# from src.features.llm.open_api import stream_openai, invoke_openai, openai_embedding
# from src.features.retriever.service import search_and_unpack_results
# # from src.features.chat.utils import ChatbotResponseHandler
# from src.features.chat.followup import process_queries
# import time
# import asyncio
# from typing import Tuple
# import json
# from src.features.llm.prompt_template import get_prompt_template, get_query_rephrase_template, INTENT_CLASSIFICATION_PROMPT, text_only_prompt
# from phoenix.otel import register
# from opentelemetry import trace
# from opentelemetry.trace import SpanKind, Status, StatusCode
# from opentelemetry.instrumentation.bedrock import BedrockInstrumentor
# from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues
# from openinference.instrumentation.openai import OpenAIInstrumentor
# from src.config.settings import COLLECTOR_PROJECT_NAME,COLLECTOR_ENDPOINT, MODEL_NAME

# # chatbot = ChatbotResponseHandler()

# # global log_list
# # log_list = []

# logger = get_logger(__name__)

# ## ---- Arize Phoenix Tracer Setup  ------------------------------------------------------------------------------------------------------- #

# # 1. Set tracer provider with service name
# register(project_name=COLLECTOR_PROJECT_NAME, batch=True, endpoint=COLLECTOR_ENDPOINT)

# # 2. Auto-instrument OpenAI SDK
# # BedrockInstrumentor().instrument(tracer_provider=tracer_provider)
# OpenAIInstrumentor().instrument()

# # 3. Get tracer for manual spans
# tracer = trace.get_tracer(__name__)

# client = get_bedrock_client()
# s3_client = s3client()

# parent_span = tracer.start_span("chat_chain", kind=SpanKind.SERVER)
# parent_span.set_attribute(SpanAttributes.OPENINFERENCE_SPAN_KIND, "chain")

# ctx = trace.set_span_in_context(parent_span)
 
# TEMP_IMAGE_DIR = "/tmp/chatbot_images"
# os.makedirs(TEMP_IMAGE_DIR, exist_ok=True)

# def download_s3_image_to_local(s3_uris):
#     if isinstance(s3_uris, str):
#         s3_uris = [s3_uris]
#         return_single = True
#     else:
#         return_single = False

#     local_paths = []

#     for uri in s3_uris:
#         try:
#             parsed = urlparse(str(uri))
#             bucket = parsed.netloc
#             key = parsed.path.lstrip('/')
#             if not bucket or not key:
#                 logger.error(f"Invalid S3 URI: {uri}")
#                 local_paths.append(None)
#                 continue

#             file_name = os.path.basename(key)
#             local_path = os.path.join(TEMP_IMAGE_DIR, file_name)

#             # Check and download
#             try:
#                 s3_client.head_object(Bucket=bucket, Key=key)
#                 if not os.path.exists(local_path):
#                     s3_client.download_file(bucket, key, local_path)
#                     logger.info(f"Downloaded to: {local_path}")
#             except Exception as e:
#                 logger.error(f"S3 error for {uri}: {e}")
#                 local_paths.append(None)
#                 continue

#             # Final validation
#             local_paths.append(local_path if os.path.isfile(local_path) else None)

#         except Exception as e:
#             logger.error(f"Failed to handle {uri}: {e}")
#             local_paths.append(None)

#     return local_paths[0] if return_single else local_paths



# async def generate_response_with_text(query, doc_name, chat_history = None, db_name = None , prompt_tag = None):

#     # vec_results = await search_and_unpack_results(query, doc_name, db_name)

#     # Handle empty or invalid chat_history
#     if not chat_history:
#         chat_history_process = []
#     else:
#         chat_history_process = ast.literal_eval(chat_history) if isinstance(chat_history, str) else chat_history
#         # log_list.append({"chat_history": chat_history_process})


#     # Get the 3rd last message if available
#     if len(chat_history_process) >= 3:
#         previous_message = chat_history_process[-3]
#         if isinstance(previous_message, dict):
#             previous_message = previous_message.get("message", str(previous_message))
#         else:
#             previous_message = str(previous_message)

#         query_merge = process_queries(previous_message, query)
#         vec_results = await search_and_unpack_results(query_merge, doc_name, db_name)
#     else:
#         vec_results = await search_and_unpack_results(query, doc_name, db_name)

    
        
#     print('\n\n\n\n\n vec_results:',vec_results["vector_search"],'\n\n\n\n\n')
    
#     if vec_results:
#         doc_name = vec_results["vector_search"]["doc_name"]
#         # result_len = len(vec_results["vector_search"]["text"])
#         chunk_number = vec_results["vector_search"]["chunk_number"]
#         text = vec_results["vector_search"]["text"]
#         image_paths = vec_results["vector_search"]["image_path"] 
#         print("image_paths:",image_paths)
#         similarity = vec_results["vector_search"]["similarity"]
#         page_num = vec_results["vector_search"]["page_number"] if vec_results["vector_search"]["page_number"] else None


#         print("chunk_number:",chunk_number)

#         final_text = "\n\n".join(
#                         f"Chunk_{i+1} \n\n Doc_name : {doc_name[i]}\nPage: {str(page_num[i])}\nText:\n{str(text[i])}\n\n\n{'-'*80}"
#                         for i in range(len(text))
#                     )
#         # log_list.append({"retrival_text": final_text})
#         print('image_paths:---->',image_paths)

#     else:
#         text = None
#         image_paths = None

#     # Download image if it exists and is an S3 path
#     local_image_path = None

#     if image_paths and isinstance(image_paths, list):
#         image_paths = list(set(chain.from_iterable(image_paths)))
#         image_paths = [p for p in image_paths if p]  
#         print('image_paths_after:',image_paths)

#     if image_paths:
#         local_image_path = []
#         for i in range(len(image_paths)):
#             local_image_path.append(download_s3_image_to_local(image_paths[i]))
#         print("local_image_path:",local_image_path)
#     else:
#         local_image_path = None

#     # log_list.append({"image_path": image_paths})

#     if text:
#         # print("tag------------------------------------->",prompt_tag)
#         prompt = get_prompt_template(promptTemplate_type=prompt_tag)
#         try:
#             rephrase_prompt = get_query_rephrase_template(tag = prompt_tag)
#             query = invoke_openai(prompt=rephrase_prompt.format(query=query))
#         except Exception as e:
#             print("Query rephrase failed:", e)
#             query = query  # fallback    
#         user_msg = prompt.format(
#                 context=final_text,
#                 question=query,
#                 history=str(chat_history_process)  # ensure string
#             )
        
#         # log_list.append({"System_prompt_final_answer": prompt})

#     else:
#         user_msg = text_only_prompt(chat_history, text, query)
#         # log_list.append({"System_prompt_final_answer": text_only_prompt({},{},{})})
#         # user_msg_prompt = text_only_prompt({}, {}, {})


#     return user_msg, local_image_path, final_text, image_paths

# # def query_handler(query) -> Tuple[str, str]:
# #     """
# #     Returns (label, content).
# #     Safe: uses json.loads, handles null content, and logs safely.
# #     """
# #     system_prompt = INTENT_CLASSIFICATION_PROMPT
# #     # ensure log_list exists and is a list
# #     log_list.append({"intent_classification_prompt": system_prompt})
    
# #     prompt = f"{system_prompt}\n\nQuery: {query}\n\nAnswer:"
# #     response_raw = invoke_openai(prompt)
# #     log_list.append({"intent_classification_response": response_raw})

# #     print("Raw result:", response_raw)

# #     # parse as JSON (LLM returns JSON with null/true/false)
# #     try:
# #         response = json.loads(response_raw)
# #     except Exception as e:
# #         print("JSON parse error in query_handler:", e, "raw:", response_raw)
# #         # return safe fallback so caller won't crash
# #         return "error", "Invalid LLM response"

# #     # LLM uses "type" and "content" — handle missing keys and nulls
# #     label = response.get("type") or response.get("label") or "unknown"
# #     content = response.get("content", "")
# #     if content is None:           # JSON null -> Python None
# #         content = ""

# #     # normalize common misspellings if needed:
# #     if label == "domian":        # guard against previous typo in models/prompts
# #         label = "domain"

# #     print("Query handler:", label)
# #     return label, content
    
# def query_handler(query):
#     system_prompt = INTENT_CLASSIFICATION_PROMPT
#     prompt = f"{system_prompt}\n\nQuery: {query}\n\nAnswer:"
#     # log_list.append({"intent_classification_prompt": prompt})
#     response_raw = invoke_openai(prompt)
#     response = ast.literal_eval(response_raw)
#     label,res = response["type"],response["content"]
#     print("Raw result:", response_raw)
#     return label,res,prompt,response_raw


# #intent classification query
# async def process_query(query, doc_name, chat_history, db_name, prompt_tag):
#     try:
#         with tracer.start_as_current_span("rag_log", kind=SpanKind.SERVER) as parent_span:
#             # Set core span attributes
#             parent_span.set_attribute("openinference.span_kind", OpenInferenceSpanKindValues.LLM.value)
#             parent_span.set_attribute(SpanAttributes.INPUT_VALUE, query)
#             parent_span.set_attribute(SpanAttributes.LLM_MODEL_NAME, MODEL_NAME)
#             logger.info(f"Input query: {query}")

            
#             with tracer.start_as_current_span("retrivals",kind = SpanKind.INTERNAL) as retrival_span:
#                 handler,response,prompt,class_res = query_handler(query)
#                 print(f"Query handler: {handler}")
#                 retrival_span.set_attribute(SpanAttributes.LLM_PROMPT_TEMPLATE, prompt)
#                 retrival_span.set_attribute(SpanAttributes.OUTPUT_VALUE, class_res)
#                 retrival_span.set_attribute(SpanAttributes.LLM_MODEL_NAME, MODEL_NAME)

#                 # Classify query
#                 if handler == "domain":
#                     start_time_db = time.time()
#                     user_msg, images, final_text, image_paths= await generate_response_with_text(query, doc_name, chat_history, db_name, prompt_tag)
#                     retrival_span.set_attribute(SpanAttributes.RETRIEVAL_DOCUMENTS,final_text )
#                     retrival_span.set_attribute(SpanAttributes.LLM_INPUT_MESSAGES, image_paths)
#                     retrival_span.set_attribute("time.db_search_seconds", time.time() - start_time_db)
#                     print(f"Time taken for DB search: {time.time() - start_time_db} seconds")

#                     # Validate image files
#                     if images:
#                         for image in images:
#                             if not os.path.exists(image):
#                                 logger.error(f"Downloaded file is missing: {image}")
#                                 return  # better than yield None
#                     else:
#                         images = None

#                     logger.info(f"System prompt with context:\n{user_msg}")

#                     res_list = []
#                     start_time = time.time()

#                     # Stream chunks
#                     for chunk in stream_openai(prompt=user_msg, image_paths=images, query=query):
#                         res_list.append(chunk)
#                         yield chunk

#                     duration = time.time() - start_time
#                     print(f"Time taken for model inference: {duration} seconds")

#                     # Finalize span
#                     final_output = ''.join(res_list)
#                     with tracer.start_as_current_span("response",kind=SpanKind.SERVER) as response_span:
#                         # response_span.set_attribute(SpanAttributes.LLM_PROMPT_TEMPLATE, log_list['System_prompt_final_answer'])
#                         response_span.set_attribute(SpanAttributes.OUTPUT_VALUE, final_output)
#                         logger.info(f"Final response: {final_output}")

#                 else:
#                     # result = chatbot.detect_intent(query, domain="maintenance") #handling entry-level general query
#                     with tracer.start_as_current_span("response",kind=SpanKind.SERVER) as response_span:
#                         result = response
#                         yield result
#                         response_span.set_attribute(SpanAttributes.OUTPUT_VALUE, result)
#                         logger.info(f"Final response: {result}")

#     except Exception as e:
#        logger.error(f"Error processing query: {e}", exc_info=True)
#        parent_span.record_exception(e)
#        parent_span.set_status(Status(StatusCode.ERROR, description=str(e)))
#        raise
#     finally:
#         parent_span.end()
        

#             # without indent classification
#             # async def process_query(query, doc_name, chat_history, db_name, prompt_tag):
#             #     logger.info(f"Input query: {query}")

#             #     user_msg, images = await generate_response_with_text(query, doc_name, chat_history, db_name, prompt_tag)
#             #     logger.info(f"System prompt along with context:\n{user_msg}")

                
#             #     for chunk in stream_openai(prompt = user_msg, image_paths = images, query = query):
#             #         res_list.append(chunk)
#             #         yield chunk

#             #     print("\n\n\n\n")
#             #     logger.info(f"Final response : {''.join(res_list)}")