# import os,ast
# from urllib.parse import urlparse
# from itertools import chain
# # import shutil
# # from src.features.llm.aws_api import get_bedrock_client, get_logger, stream_vision_converse, s3client, invoke_generative_model
# # from src.features.llm.open_api import stream_openai, invoke_openai, openai_embedding
# from src.features.llm.llm_service import LLMService
# from src.features.retriever.service import search_and_unpack_results
# # from src.features.chat.utils import ChatbotResponseHandler
# from src.features.chat.experimental.followup import is_followup
# import time
# import asyncio
# from src.features.llm.prompt_template import get_prompt_template, get_query_rephrase_template,INTENT_CLASSIFICATION_PROMPT
# # chatbot = ChatbotResponseHandler()

# llm = LLMService()
# logger = get_logger(__name__)

# client = get_bedrock_client()
# s3_client = s3client()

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

#     # Get the 3rd last message if available
#     if len(chat_history_process) >= 3:
#         previous_message = chat_history_process[-3]
#         query_merge = is_followup(previous_message, query)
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

#         logger.info(f"Context: {final_text}")
        
#         print('image_paths:---->',image_paths)

        
#         # testing
#         # import csv

#         # csv_file = "N_chunks_single_row_lists.csv"

#         # file_exists = os.path.exists(csv_file)

#         # with open(csv_file, "a", newline='', encoding='utf-8') as csvfile:
#         #     writer = csv.writer(csvfile)

#         #     if not file_exists:
#         #         writer.writerow(["Doc Name", "Page Number", "Chunk Number", "Similarity"])

#         #     writer.writerow([
#         #        doc_name,
#         #        page_num,
#         #        chunk_number,
#         #        similarity
#         #     ])
    
#         # text = None
#         # image_paths = None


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


#     if text:

#         # print("tag------------------------------------->",prompt_tag)
#         prompt = get_prompt_template(promptTemplate_type=prompt_tag)
#         try:
#             rephrase_prompt = get_query_rephrase_template(tag = prompt_tag)
#             query = await llm.invoke_openai(prompt=rephrase_prompt.format(query=query))
#         except Exception as e:
#             print("Query rephrase failed:", e)
#             logger.error(f"Query rephrase failed: {e}")
#             query = query  # fallback    
#         user_msg = prompt.format(
#                 context=final_text,
#                 question=query,
#                 history=str(chat_history_process)  # ensure string
#             )
#     else:
#         user_msg = (
#             f"""You are an expert assistant answering questions using text.

#             Instruction:
#             - The text contains multiple chunks and each chunk is separated; answer based on that.
#             - Be concise and accurate. Do not use external knowledge strictly.
#             - Answer should be brief.
#             - If the context is not relevent ask user for loopup query for context relevence.
#             - The provided answer would be well structured.
            
#             Previous History:
#             {chat_history}

#             Context:
#             {text}

#             Query: {query}
#             Answer:"""
#         )

#     return user_msg, local_image_path

# res_list = []

# # async def process_query(query, doc_name, chat_history, db_name, prompt_tag):
# #     logger.info(f"Input query: {query}")

# #     user_msg, images = await generate_response_with_text(query, doc_name, chat_history, db_name, prompt_tag)
# #     logger.info(f"System prompt along with context:\n{user_msg}")

    
# #     for chunk in stream_openai(prompt = user_msg, image_paths = images, query = query):
# #         res_list.append(chunk)
# #         yield chunk

# #     print("\n\n\n\n")
# #     logger.info(f"Final response : {''.join(res_list)}")

# def query_handler(query):
#     system_prompt = INTENT_CLASSIFICATION_PROMPT
#     logger.info(f"Intent classification prompt: {system_prompt}")
#     prompt = f"{system_prompt}\n\nQuery: {query}\nAnswer:"
#     response = llm.invoke_openai(prompt)
#     logger.info(f"Intent classification response: {response}")
#     response = ast.literal_eval(response)
#     label,res = response["type"],response["content"]
#     return label, res
    

# async def process_query(query, doc_name, chat_history, db_name, prompt_tag):
#     logger.info(f"Input query: {query}")

#     # Classify query type
#     handler,res = query_handler(query)
#     print(f"Query handler: {handler}")
#     logger.info(f"Query handler: {handler}")

#     if handler == "domain":
#         # Domain-specific logic: get user message and images from DB search with prompt tag
#         start_time_db = time.time()
#         user_msg, images = await generate_response_with_text(query, doc_name, chat_history, db_name, prompt_tag)
#         end_time_db = time.time()

#         print(f"Time taken for DB search: {end_time_db - start_time_db} seconds")
#         logger.info(f"Time taken for DB search: {end_time_db - start_time_db} seconds")

#         # Validate image file paths
#         if images:
#             for image in images:
#                 if not os.path.exists(image):
#                     logger.error(f"Downloaded file is missing: {image}")
#                     yield None
#         else:
#             images = None

#         logger.info(f"System prompt along with context:\n{user_msg}")

#         # Stream the model response; yield chunks
#         res_list = []
#         start_time = time.time()
#         for chunk in llm.stream_openai(prompt=user_msg, image_paths=images, query=query):
#             res_list.append(chunk)
#             yield chunk
#         end_time = time.time()
#         print(f"Time taken for model inference: {end_time - start_time} seconds")
#         logger.info(f"Time taken for model inference: {end_time - start_time} seconds")
#         logger.info(f"Final response : {''.join(res_list)}")

#     else:
#         # Non-domain: use chatbot intent detection for a regular synchronous response
#         # result = chatbot.detect_intent(query)
#         yield res
#         logger.info(f"Final response : {str(res)}")
