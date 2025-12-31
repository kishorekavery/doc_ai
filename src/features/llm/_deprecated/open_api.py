# import os
# from langchain_openai import ChatOpenAI
# from langchain_openai.embeddings import OpenAIEmbeddings
# from langchain_core.messages import HumanMessage
# from PIL import Image
# import base64
# import io
# from typing import Generator, List
# from src.config.settings import OPENAI_API_KEY, MODEL_NAME, EMBEDDING_MODEL

# def load_image_as_data_url(path: str, resize: tuple = (512, 512)) -> str:
#     """Load image from path and return as base64 data URL"""
#     with Image.open(path) as img:
#         img = img.convert("RGB")
#         img.thumbnail(resize)
#         buffered = io.BytesIO()
#         img.save(buffered, format="PNG")
#         img_bytes = buffered.getvalue()
#         encoded = base64.b64encode(img_bytes).decode("utf-8")
#         return f"data:image/png;base64,{encoded}"

# def stream_openai(prompt: str, image_paths: List[str] = None, query: str = "") -> Generator[str, None, None]:
#     """Stream response from GPT-4o with vision capability"""
#     # Prepare content with text and images
#     content = [{"type": "text", "text": prompt}]
#     if image_paths:
#         for path in image_paths:
#             data_url = load_image_as_data_url(path)
#             content.append({
#                 "type": "image_url",
#                 "image_url": {"url": data_url}
#             })
    
#     # Initialize ChatOpenAI with streaming enabled
#     llm = ChatOpenAI(
#         model=MODEL_NAME,
#         temperature=0.7,
#         max_tokens=4096,
#         streaming=True,
#         api_key=OPENAI_API_KEY
#     )
    
#     # Create human message
#     message = HumanMessage(content=content)
    
#     try:
#         # Stream the response
#         for chunk in llm.stream([message]):
#             print(chunk)
#             text = chunk.content
#             if text:
#                 yield text
#     except Exception as e:
#         yield f"[ERROR] Streaming failed: {str(e)}"


# def invoke_openai(prompt: str, image_paths: List[str] = None, query: str = "") -> Generator[str, None, None]:
#     """Invoke response from GPT-4o with vision capability"""
#     # Prepare content with text and images
#     content = [{"type": "text", "text": prompt}]
#     if image_paths:
#         for path in image_paths:
#             data_url = load_image_as_data_url(path)
#             content.append({
#                 "type": "image_url",
#                 "image_url": {"url": data_url}
#             })
    
#     # Initialize ChatOpenAI with streaming enabled
#     llm = ChatOpenAI(
#         model= MODEL_NAME, 
#         temperature=0.7,
#         max_tokens=4096,
#         api_key=OPENAI_API_KEY
#     )
    
#     # Create human message
#     message = HumanMessage(content=content)
    
#     try:
#         # Stream the response
#         chunk = llm.invoke([message])
#         text = chunk.content
#         print("Token usage: ", chunk.response_metadata['token_usage'])
#         return text
#     except Exception as e:
#         return f"[ERROR] Invoke failed: {str(e)}"
    
# def openai_embedding(prompt: str):
#     "Initiate and return an OpenAI embedding model"
#     embeddings = OpenAIEmbeddings(model=EMBEDDING_MODEL,api_key=OPENAI_API_KEY)
#     query_result = embeddings.embed_query(prompt)
#     return query_result
