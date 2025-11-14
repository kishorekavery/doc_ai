import os,ast
from urllib.parse import urlparse
from itertools import chain
# import shutil
from llm_inv.aws_api import get_bedrock_client, get_logger, stream_vision_converse, s3client, invoke_generative_model
from llm_inv.open_api import stream_openai, invoke_openai, openai_embedding
from retriver.retriver import search_and_unpack_results
from retriver.general import ChatbotResponseHandler
from retriver.followup import process_queries
import time
import asyncio
from llm_inv.prompt_template import get_prompt_template, get_query_rephrase_template
chatbot = ChatbotResponseHandler()

logger = get_logger(__name__)

client = get_bedrock_client()
s3_client = s3client()

TEMP_IMAGE_DIR = "/tmp/chatbot_images"
os.makedirs(TEMP_IMAGE_DIR, exist_ok=True)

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

            # Check and download
            try:
                s3_client.head_object(Bucket=bucket, Key=key)
                if not os.path.exists(local_path):
                    s3_client.download_file(bucket, key, local_path)
                    logger.info(f"Downloaded to: {local_path}")
            except Exception as e:
                logger.error(f"S3 error for {uri}: {e}")
                local_paths.append(None)
                continue

            # Final validation
            local_paths.append(local_path if os.path.isfile(local_path) else None)

        except Exception as e:
            logger.error(f"Failed to handle {uri}: {e}")
            local_paths.append(None)

    return local_paths[0] if return_single else local_paths



async def generate_response_with_text(query, doc_name, chat_history = None, db_name = None , prompt_tag = None):

    # vec_results = await search_and_unpack_results(query, doc_name, db_name)

    # Handle empty or invalid chat_history
    if not chat_history:
        chat_history_process = []
    else:
        chat_history_process = ast.literal_eval(chat_history) if isinstance(chat_history, str) else chat_history

    # Get the 3rd last message if available
    if len(chat_history_process) >= 3:
        previous_message = chat_history_process[-3]
        if isinstance(previous_message, dict):
            previous_message = previous_message.get("message", str(previous_message))
        else:
            previous_message = str(previous_message)

        query_merge = process_queries(previous_message, query)
        vec_results = await search_and_unpack_results(query_merge, doc_name, db_name)
    else:
        vec_results = await search_and_unpack_results(query, doc_name, db_name)

    
        
    print('\n\n\n\n\n vec_results:',vec_results["vector_search"],'\n\n\n\n\n')
    if vec_results:
        doc_name = vec_results["vector_search"]["doc_name"]
        # result_len = len(vec_results["vector_search"]["text"])
        chunk_number = vec_results["vector_search"]["chunk_number"]
        text = vec_results["vector_search"]["text"]
        image_paths = vec_results["vector_search"]["image_path"] 
        print("image_paths:",image_paths)
        similarity = vec_results["vector_search"]["similarity"]
        page_num = vec_results["vector_search"]["page_number"] if vec_results["vector_search"]["page_number"] else None


        print("chunk_number:",chunk_number)

        final_text = "\n\n".join(
                        f"Chunk_{i+1} \n\n Doc_name : {doc_name[i]}\nPage: {str(page_num[i])}\nText:\n{str(text[i])}\n\n\n{'-'*80}"
                        for i in range(len(text))
                    )
        
        print('image_paths:---->',image_paths)

        
        # testing
        # import csv

        # csv_file = "N_chunks_single_row_lists.csv"

        # file_exists = os.path.exists(csv_file)

        # with open(csv_file, "a", newline='', encoding='utf-8') as csvfile:
        #     writer = csv.writer(csvfile)

        #     if not file_exists:
        #         writer.writerow(["Doc Name", "Page Number", "Chunk Number", "Similarity"])

        #     writer.writerow([
        #        doc_name,
        #        page_num,
        #        chunk_number,
        #        similarity
        #     ])
    
        # text = None
        # image_paths = None


    else:
        text = None
        image_paths = None

    # Download image if it exists and is an S3 path
    local_image_path = None

    if image_paths and isinstance(image_paths, list):
        image_paths = list(set(chain.from_iterable(image_paths)))
        image_paths = [p for p in image_paths if p]  
        print('image_paths_after:',image_paths)


    if image_paths:
        local_image_path = []
        for i in range(len(image_paths)):
            local_image_path.append(download_s3_image_to_local(image_paths[i]))
        print("local_image_path:",local_image_path)
    else:
        local_image_path = None


    if text:

        # print("tag------------------------------------->",prompt_tag)
        prompt = get_prompt_template(promptTemplate_type=prompt_tag)
        try:
            rephrase_prompt = get_query_rephrase_template(tag = prompt_tag)
            query = await invoke_openai(prompt=rephrase_prompt.format(query=query))
        except Exception as e:
            print("Query rephrase failed:", e)
            query = query  # fallback    
        user_msg = prompt.format(
                context=final_text,
                question=query,
                history=str(chat_history_process)  # ensure string
            )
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

    return user_msg, local_image_path

res_list = []
async def process_query(query, doc_name, chat_history, db_name, prompt_tag):
    logger.info(f"Input query: {query}")

    user_msg, images = await generate_response_with_text(query, doc_name, chat_history, db_name, prompt_tag)
    logger.info(f"System prompt along with context:\n{user_msg}")

    
    for chunk in stream_openai(prompt = user_msg, image_paths = images, query = query):
        res_list.append(chunk)
        yield chunk

    print("\n\n\n\n")
    logger.info(f"Final response : {''.join(res_list)}")

# def query_handler(query):
#     system_prompt = """
#             You are an intelligent query classifier for a maintenance-focused assistant.

#             Your task is to analyze user queries and classify them into one of two categories:

#             1. domain     — If the query is specifically related to maintenance, asset management, machine health, failure diagnostics, troubleshooting, preventive or predictive maintenance, breakdowns, CMMS functions, SOPs, spare parts, technician tasks, or factory equipment issues.

#             2. non-domain — If the query is general-purpose (e.g., greetings, casual conversation, small talk, unrelated knowledge) or improper (e.g., irrelevant, incomplete, offensive, or nonsensical).

#             ### Guidelines:

#             - Use `domain` for technical or operational queries related to:
#             - Maintenance procedures (e.g., lubrication schedules, inspection protocols)
#             - Equipment issues and diagnostics (e.g., “motor not starting”, “temperature too high”)
#             - CMMS tasks (e.g., work order tracking, PM schedules)
#             - Root cause analysis, checklists, technician duties
#             - Any maintenance-related problem or question

#             - Use `non-domain` for:
#             - General or casual questions unrelated to maintenance
#             - Chit-chat, greetings, jokes, or philosophical questions
#             - Incomplete, random, or nonsensical input
#             - Offensive or inappropriate queries

#             ### Examples:

#             Query: What is the maintenance interval for air compressors?
#             Answer: domain

#             Query: How do I fix vibration issues in the pump?
#             Answer: domain

#             Query: What is your name?
#             Answer: non-domain

#             Query: Good morning!
#             Answer: non-domain

#             Query: ajshdkashd?s
#             Answer: non-domain

#             Query: Suggest spare parts needed for preventive maintenance.
#             Answer: domain

#             Query: Machine is overheating and tripping repeatedly.
#             Answer: domain

#             Return only one of the two labels: `domain` or `non-domain`.
#             """

#     prompt = f"{system_prompt}\n\nQuery: {query}\nAnswer:"
#     response = invoke_generative_model(client, prompt)
#     # response = invoke_openai(prompt)
#     return response
    

# async def process_query(query, doc_name, chat_history, db_name):
#     logger.info(f"Input query: {query}")

#     handler = str(query_handler(query)).strip().lower()
#     print(f"Query handler: {handler}")

#     if handler == "domain":
#         # Domain-specific logic
#         start_time_db = time.time()
#         user_msg, images = await generate_response_with_text(query, doc_name, chat_history, db_name)
#         end_time_db = time.time()
#         print(f"Time taken for DB search: {end_time_db - start_time_db} seconds")

#         if images:
#             for image in images:
#                 if not os.path.exists(image):
#                     logger.error(f"Downloaded file is missing: {image}")
#                     return None
#         else:
#             images = None

        
#         logger.info(f"System prompt along with context:\n{user_msg}")
#         start_time = time.time()
#         # result = stream_vision_converse(client, user_msg, images, query)
#         result = stream_openai(user_msg,images,query)
#         end_time = time.time()
#         print(f"Time taken for model inference: {end_time - start_time} seconds")
#         if images:
#             logger.info(f"Images passed to vision model: {images}")

        
#     else:
#         # General or non-domain logic
#         result = chatbot.detect_intent(query)

    
#     return result



