import os
import asyncio
import json
import ast
import traceback
from typing import Generator, List, Optional

import boto3

from langchain_openai import ChatOpenAI
from langchain_openai.embeddings import OpenAIEmbeddings
from langchain_core.messages import HumanMessage
from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode
from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues

from src.config.log import get_logger
from src.config.settings import (
    OPENAI_API_KEY,
    MODEL_NAME,
    EMBEDDING_MODEL,
    AWS_ACCESS_KEY,
    AWS_SECRET_KEY,
    AWS_REGION,
    BEDROCK_MODEL,
    MAX_TOKENS,
    TEMPERATURE,
    INTENT_CLASS_MODEL,
    QUERY_REPHRASE_MODEL,
    FINAL_CHAT_MODEL,
    GUARDRAILS_MODEL
)

tracer = trace.get_tracer(__name__)


class BedrockModelAdapter:
    """Base class for Bedrock model adapters."""
    def format_body(self, payload: dict, model_id: str) -> dict:
        raise NotImplementedError

    def extract_generation(self, response_body: dict, model_id: str) -> str:
        raise NotImplementedError


class AnthropicAdapter(BedrockModelAdapter):
    """Adapter for Anthropic models on Bedrock."""
    def format_body(self, payload: dict, model_id: str) -> dict:
        return {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": payload.get("max_gen_len", 2048),
            "messages": [{"role": "user", "content": [{"type": "text", "text": payload.get("prompt")}]}]
        }

    def extract_generation(self, response_body: dict, model_id: str) -> str:
        if "content" in response_body and response_body["content"]:
            return response_body["content"][0].get("text", "")
        return str(response_body)


class MetaAdapter(BedrockModelAdapter):
    """Adapter for Meta Llama models on Bedrock."""
    def format_body(self, payload: dict, model_id: str) -> dict:
        return payload

    def extract_generation(self, response_body: dict, model_id: str) -> str:
        return response_body.get("generation", "")


class AmazonAdapter(BedrockModelAdapter):
    """Adapter for Amazon Titan models on Bedrock."""
    def format_body(self, payload: dict, model_id: str) -> dict:
        return {
            "inferenceConfig": {"max_new_tokens": payload.get("max_gen_len", 2048)},
            "messages": [{"role": "user", "content": [{"text": payload.get("prompt")}]}]
        }

    def extract_generation(self, response_body: dict, model_id: str) -> str:
        if "output" in response_body and "message" in response_body["output"]:
            content_list = response_body["output"]["message"].get("content", [])
            if content_list:
                return content_list[0].get("text", "")
        return str(response_body)


class GoogleAdapter(BedrockModelAdapter):
    """Adapter for Google Gemini models on Bedrock."""
    def format_body(self, payload: dict, model_id: str) -> dict:
        return {
            "messages": [{"role": "user", "content": payload.get("prompt")}],
            "max_tokens": payload.get("max_gen_len", 2048),
            "temperature": payload.get("temperature", 0.5)
        }

    def extract_generation(self, response_body: dict, model_id: str) -> str:
        if "choices" in response_body and response_body["choices"]:
            msg = response_body["choices"][0].get("message", {})
            return msg.get("content", "")
        return str(response_body)


class DefaultAdapter(BedrockModelAdapter):
    """Default adapter fallback."""
    def format_body(self, payload: dict, model_id: str) -> dict:
        return payload

    def extract_generation(self, response_body: dict, model_id: str) -> str:
        return response_body.get("generation") or str(response_body)


class BedrockAdapterFactory:
    """Factory to retrieve correct model adapter based on model ID."""
    @staticmethod
    def get_adapter(model_id: str) -> BedrockModelAdapter:
        model_id_lower = model_id.lower()
        if "anthropic" in model_id_lower:
            return AnthropicAdapter()
        elif "meta" in model_id_lower:
            return MetaAdapter()
        elif "amazon" in model_id_lower:
            return AmazonAdapter()
        elif "google" in model_id_lower:
            return GoogleAdapter()
        return DefaultAdapter()


class LLMService:
    """
    Unified LLM Service
    - OpenAI (chat, vision, embeddings)
    - AWS Bedrock (text, vision, embeddings)
    """

    def __init__(self):
        self.logger = get_logger(self.__class__.__name__)
        self._bedrock_client = None



    def openai_stream(
        self,
        prompt: str,
        model_id: Optional[str] = None
    ) -> Generator[str, None, None]:
        """Streaming OpenAI text response."""
        content = [{"type": "text", "text": prompt}]

        llm = ChatOpenAI(
            model=model_id or MODEL_NAME,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
            streaming=True,
            stream_options={"include_usage": True},
            api_key=OPENAI_API_KEY
        )

        message = HumanMessage(content=content)

        with tracer.start_as_current_span(
            "openai_stream",
            kind=SpanKind.CLIENT,
            attributes={
                SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.LLM.value,
                SpanAttributes.INPUT_VALUE: prompt,
            }
        ) as span:
            output = []
            try:
                for chunk in llm.stream([message]):
                    if chunk.content:
                        output.append(chunk.content)
                        yield chunk.content
                    
                    if hasattr(chunk, "usage_metadata") and chunk.usage_metadata:
                        usage = chunk.usage_metadata
                        span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_PROMPT, usage.get("input_tokens", 0))
                        span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_COMPLETION, usage.get("output_tokens", 0))
                        span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_TOTAL, usage.get("total_tokens", 0))

                span.set_attribute(SpanAttributes.OUTPUT_VALUE, "".join(output))
                span.set_status(Status(StatusCode.OK))
            except Exception as e:
                span.record_exception(e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                yield f"[ERROR] OpenAI stream failed: {str(e)}"

    def openai_invoke(
        self,
        prompt: str,
        model_id: Optional[str] = None
    ) -> str:
        """Non-stream OpenAI text response."""
        content = [{"type": "text", "text": prompt}]

        llm = ChatOpenAI(
            model=model_id or MODEL_NAME,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
            api_key=OPENAI_API_KEY
        )

        with tracer.start_as_current_span(
            "openai_invoke",
            kind=SpanKind.CLIENT,
            attributes={
                SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.LLM.value,
                SpanAttributes.INPUT_VALUE: prompt,
            }
        ) as span:
            try:
                response = llm.invoke([HumanMessage(content=content)])
                
                usage = response.response_metadata.get("token_usage", {})
                if usage:
                    self.logger.info(f"Token usage: {usage}")
                    span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_PROMPT, usage.get("prompt_tokens", 0))
                    span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_COMPLETION, usage.get("completion_tokens", 0))
                    span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_TOTAL, usage.get("total_tokens", 0))
                
                span.set_attribute(SpanAttributes.OUTPUT_VALUE, response.content)
                span.set_status(Status(StatusCode.OK))
                return response.content
            except Exception as e:
                span.record_exception(e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                return f"[ERROR] OpenAI invoke failed: {str(e)}"

    def openai_embedding(self, text: str) -> List[float]:
        """OpenAI embedding."""
        embeddings = OpenAIEmbeddings(
            model=EMBEDDING_MODEL,
            api_key=OPENAI_API_KEY
        )
        return embeddings.embed_query(text)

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
        model_id: Optional[str] = None
        ) -> Generator[str, None, None]:
        """Streaming Bedrock text response."""
        client = self.bedrock_client()

        content = [{"text": prompt}]
        messages = [{"role": "user", "content": content}]
        inference_config = {
            "maxTokens": MAX_TOKENS,
            "temperature": TEMPERATURE,
            "topP": 0.3
        }

        with tracer.start_as_current_span(
            "bedrock_stream",
            kind=SpanKind.CLIENT,
            attributes={
                SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.LLM.value,
                SpanAttributes.INPUT_VALUE: prompt,
            }
        ) as span:
            output = []
            try:
                response = client.converse_stream(
                    modelId=model_id or BEDROCK_MODEL,
                    messages=messages,
                    inferenceConfig=inference_config
                )

                for event in response.get("stream", []):
                    if "contentBlockDelta" in event:
                        text = event["contentBlockDelta"]["delta"].get("text")
                        if text:
                            output.append(text)
                            yield text
                    
                    if "metadata" in event and "usage" in event["metadata"]:
                        usage = event["metadata"]["usage"]
                        span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_PROMPT, usage.get("inputTokens", 0))
                        span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_COMPLETION, usage.get("outputTokens", 0))
                        span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_TOTAL, usage.get("totalTokens", 0))

                span.set_attribute(SpanAttributes.OUTPUT_VALUE, "".join(output))
                span.set_status(Status(StatusCode.OK))
            except Exception as e:
                span.record_exception(e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                yield f"[ERROR] Bedrock vision stream failed: {str(e)}"

    def bedrock_invoke(self, prompt: str, model_id: Optional[str] = None) -> str:
        """Non-stream Bedrock text model."""
        client = self.bedrock_client()
        active_model = model_id or BEDROCK_MODEL

        payload = {
            "prompt": prompt,
            "temperature": TEMPERATURE,
            "max_gen_len": MAX_TOKENS
        }

        adapter = BedrockAdapterFactory.get_adapter(active_model)
        body = adapter.format_body(payload, active_model)

        with tracer.start_as_current_span(
            "bedrock_invoke",
            kind=SpanKind.CLIENT,
            attributes={
                SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.LLM.value,
                SpanAttributes.INPUT_VALUE: prompt,
            }
        ) as span:
            try:
                response = client.invoke_model(
                    modelId=active_model,
                    contentType="application/json",
                    accept="application/json",
                    body=json.dumps(body)
                )
                data = json.loads(response["body"].read())
                result = adapter.extract_generation(data, active_model)

                headers = response.get("ResponseMetadata", {}).get("HTTPHeaders", {})
                prompt_tokens = int(headers.get("x-amzn-bedrock-input-token-count", 0))
                completion_tokens = int(headers.get("x-amzn-bedrock-output-token-count", 0))
                total_tokens = prompt_tokens + completion_tokens

                span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_PROMPT, prompt_tokens)
                span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_COMPLETION, completion_tokens)
                span.set_attribute(SpanAttributes.LLM_TOKEN_COUNT_TOTAL, total_tokens)

                span.set_attribute(SpanAttributes.OUTPUT_VALUE, result)
                span.set_status(Status(StatusCode.OK))
                return result
            except Exception as e:
                self.logger.error(traceback.format_exc())
                span.record_exception(e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                return None

    async def aopenai_invoke(
        self,
        prompt: str
    ) -> str:
        """
        Async wrapper around openai_invoke (runs in thread pool).
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.openai_invoke(prompt=prompt),
        )

    async def aopenai_stream(
        self,
        prompt: str
    ):
        """
        Async wrapper around openai_stream.
        Yields chunks while underlying sync generator runs in a thread.
        """
        loop = asyncio.get_event_loop()

        # Collect chunks from sync generator in a worker thread
        def _collect_chunks():
            return list(self.openai_stream(prompt=prompt))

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
        prompt: str
    ):
        """
        Async wrapper around bedrock_stream.
        """
        loop = asyncio.get_event_loop()

        def _collect_chunks():
            return list(self.bedrock_stream(prompt=prompt))

        chunks = await loop.run_in_executor(None, _collect_chunks)

        for chunk in chunks:
            yield chunk
