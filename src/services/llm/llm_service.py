import os
import io
import asyncio
import json
import ast
import base64
import traceback
from typing import Generator, List, Optional

import boto3
from PIL import Image

from langchain_openai import ChatOpenAI
from langchain_openai.embeddings import OpenAIEmbeddings
from langchain_core.messages import HumanMessage
from src.config.log import get_logger
from src.config.settings import (
    OPENAI_API_KEY,
    MODEL_NAME,
    EMBEDDING_MODEL,
    AWS_ACCESS_KEY,
    AWS_SECRET_KEY,
    AWS_REGION,
    LLAMA_MODEL,
    MAX_TOKENS,
    TEMPERATURE
)

class LLMService:
    """
    Unified LLM Service
    - OpenAI (chat, vision, embeddings)
    - AWS Bedrock (text, vision, embeddings)
    """

    def __init__(self):
        self.logger = get_logger(self.__class__.__name__)
        self._bedrock_client = None

    #Common utils
    @staticmethod
    def _load_image_as_data_url(
        path: str, resize: tuple = (512, 512)
    ) -> str:
        """Convert image to base64 data URL (OpenAI Vision)."""
        with Image.open(path) as img:
            img = img.convert("RGB")
            img.thumbnail(resize)
            buffer = io.BytesIO()
            img.save(buffer, format="PNG")
            encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
            return f"data:image/png;base64,{encoded}"

    @staticmethod
    def _load_and_resize_image_bytes(
        path: str, max_size=(1024, 1024)
    ) -> Optional[bytes]:
        """Load image and return resized PNG bytes (Bedrock Vision)."""
        if not os.path.exists(path):
            return None

        with Image.open(path) as img:
            if img.mode not in ["RGB", "RGBA"]:
                img = img.convert("RGB")
            img.thumbnail(max_size)
            buffer = io.BytesIO()
            img.save(buffer, format="PNG")
            return buffer.getvalue()

    #openai_streaming
    def openai_stream(
        self,
        prompt: str,
        image_paths: Optional[List[str]] = None
    ) -> Generator[str, None, None]:
        """Streaming OpenAI vision/text response."""
        content = [{"type": "text", "text": prompt}]

        if image_paths:
            for path in image_paths:
                if not path:
                    continue
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": self._load_image_as_data_url(path)
                    }
                })

        llm = ChatOpenAI(
            model=MODEL_NAME,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
            streaming=True,
            stream_options={"include_usage": True},
            api_key=OPENAI_API_KEY
        )

        message = HumanMessage(content=content)

        try:
            for chunk in llm.stream([message]):
                if chunk.content:
                    yield chunk.content
        except Exception as e:
            yield f"[ERROR] OpenAI stream failed: {str(e)}"

    def openai_invoke(
        self,
        prompt: str,
        image_paths: Optional[List[str]] = None
    ) -> str:
        """Non-stream OpenAI vision/text."""
        content = [{"type": "text", "text": prompt}]

        if image_paths:
            for path in image_paths:
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": self._load_image_as_data_url(path)
                    }
                })

        llm = ChatOpenAI(
            model=MODEL_NAME,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
            api_key=OPENAI_API_KEY
        )

        try:
            response = llm.invoke([HumanMessage(content=content)])
            self.logger.info(
                f"Token usage: {response.response_metadata.get('token_usage')}"
            )
            return response.content
        except Exception as e:
            return f"[ERROR] OpenAI invoke failed: {str(e)}"

    #openai_embedding
    def openai_embedding(self, text: str) -> List[float]:
        """OpenAI embedding."""
        embeddings = OpenAIEmbeddings(
            model=EMBEDDING_MODEL,
            api_key=OPENAI_API_KEY
        )
        return embeddings.embed_query(text)

    #bedrock_client
    def bedrock_client(self):
        """Lazy-init Bedrock client."""
        if not self._bedrock_client:
            session = boto3.Session(
                aws_access_key_id=AWS_ACCESS_KEY,
                aws_secret_access_key=AWS_SECRET_KEY,
                region_name=AWS_REGION,
                aws_session_token=None # Explicitly no token
            )
            self._bedrock_client = session.client("bedrock-runtime")
        return self._bedrock_client

    #bedrock_embedding
    def bedrock_embedding(self, text: str) -> List[float]:
        """Titan embedding via Bedrock."""
        client = self.bedrock_client()

        payload = {"inputText": text}
        response = client.invoke_model(
            modelId="amazon.titan-embed-text-v2:0",
            contentType="application/json",
            accept="application/json",
            body=json.dumps(payload)
        )

        body = ast.literal_eval(response["body"].read().decode())
        return body["embedding"]

    def bedrock_stream(
        self,
        prompt: str,
        image_paths: List[str]
        ) -> Generator[str, None, None]:
        """Streaming Bedrock vision response (Converse API)."""
        client = self.bedrock_client()

        content = [{"text": prompt}]
        if image_paths:
            image_bytes = self._load_and_resize_image_bytes(image_paths[0])
            content.append({
                "image": {
                    "format": "png",
                    "source": {"bytes": image_bytes}
                }
            })

        messages = [{"role": "user", "content": content}]
        inference_config = {
            "maxTokens": MAX_TOKENS,
            "temperature": TEMPERATURE,
            "topP": 0.3
        }

        try:
            response = client.converse_stream(
                modelId=LLAMA_MODEL,
                messages=messages,
                inferenceConfig=inference_config
            )

            for event in response.get("stream", []):
                if "contentBlockDelta" in event:
                    text = event["contentBlockDelta"]["delta"].get("text")
                    if text:
                        yield text

        except Exception as e:
            yield f"[ERROR] Bedrock vision stream failed: {str(e)}"

    def bedrock_invoke(self, prompt: str) -> str:
        """Non-stream Bedrock text model."""
        client = self.bedrock_client()

        payload = {
            "prompt": prompt,
            "temperature": TEMPERATURE,
            "max_gen_len": MAX_TOKENS
        }

        try:
            response = client.invoke_model(
                modelId=LLAMA_MODEL,
                contentType="application/json",
                accept="application/json",
                body=json.dumps(payload)
            )
            data = json.loads(response["body"].read())
            return data.get("generation") or data
        except Exception:
            self.logger.error(traceback.format_exc())
            return None

    async def aopenai_invoke(
        self,
        prompt: str,
        image_paths: Optional[List[str]] = None,
    ) -> str:
        """
        Async wrapper around openai_invoke (runs in thread pool).
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.openai_invoke(prompt=prompt, image_paths=image_paths),
        )

    async def aopenai_stream(
        self,
        prompt: str,
        image_paths: Optional[List[str]] = None,
    ):
        """
        Async wrapper around openai_stream.
        Yields chunks while underlying sync generator runs in a thread.
        """
        loop = asyncio.get_event_loop()

        # Collect chunks from sync generator in a worker thread
        def _collect_chunks():
            return list(self.openai_stream(prompt=prompt, image_paths=image_paths))

        chunks = await loop.run_in_executor(None, _collect_chunks)

        for chunk in chunks:
            yield chunk

    async def abedrock_embedding(self, text: str) -> List[float]:
        """
        Async wrapper around bedrock_embedding.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, lambda: self.bedrock_embedding(text))

    async def abedrock_invoke(self, prompt: str) -> Optional[str]:
        """
        Async wrapper around bedrock_invoke.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, lambda: self.bedrock_invoke(prompt))

    async def abedrock_stream(
        self,
        prompt: str,
        image_paths: List[str],
    ):
        """
        Async wrapper around bedrock_stream.
        """
        loop = asyncio.get_event_loop()

        def _collect_chunks():
            return list(self.bedrock_stream(prompt=prompt, image_paths=image_paths))

        chunks = await loop.run_in_executor(None, _collect_chunks)

        for chunk in chunks:
            yield chunk
    