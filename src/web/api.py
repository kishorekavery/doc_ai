import os

# Disable metrics/logs to prevent connection errors to default 4318 port
os.environ["OTEL_METRICS_EXPORTER"] = "none"
os.environ["OTEL_LOGS_EXPORTER"] = "none"

from contextlib import asynccontextmanager
from typing import List, Optional, Dict

from fastapi import FastAPI, BackgroundTasks
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel, field_validator
from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode
from openinference.semconv.trace import SpanAttributes, OpenInferenceSpanKindValues

from src.config import get_logger
from src.services import process_query
from src.web.quota import user_quota_limiter, increment_user_quota
from src.services.chat.tracing import current_db_var

logger = get_logger(__name__)

LOG_FILE = "logs/app.log"


class Query(BaseModel):
    user_input: str
    doc_names: List[str] = []
    database_name: str
    prompt_type: str
    user_id: Optional[int] = None
    facm_code: Optional[str] = None
    chat_history: List[Dict[str, str]] = []

    @field_validator("user_input", "database_name", "prompt_type")
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Field cannot be empty or whitespace only")
        return v

    @field_validator("user_id")
    @classmethod
    def positive_user_id(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v <= 0:
            raise ValueError("user_id must be a positive integer")
        return v


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title="RAG Chat API with Phoenix Tracing", lifespan=lifespan)


@app.post("/query")
async def query_endpoint(query: Query, background_tasks: BackgroundTasks):
    current_db_var.set(query.database_name)
    
    logger.info(
        "Received query: %s for docs=%s db=%s prompt_type=%s user_id=%s facm_code=%s history_len=%d",
        query.user_input,
        query.doc_names,
        query.database_name,
        query.prompt_type,
        query.user_id,
        query.facm_code,
        len(query.chat_history),
    )

    tracer = trace.get_tracer(__name__)
    
    # Start the root span for the entire chat pipeline
    root_span = tracer.start_span(
        "chat_chain",
        kind=SpanKind.SERVER,
        attributes={
            SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.CHAIN.value,
            SpanAttributes.INPUT_VALUE: query.user_input,
        }
    )
    
    try:
        # Run rate limiter within the root span context
        with trace.use_span(root_span, end_on_exit=False):
            await user_quota_limiter(query, root_span)
    except Exception as e:
        root_span.end()
        raise e

    async def event_stream():
        current_db_var.set(query.database_name)
        full_response = ""
        success = False
        
        # Keep the chat_chain span open during the streaming response
        with trace.use_span(root_span, end_on_exit=True):
            try:
                async for chunk in process_query(
                    query.user_input,
                    query.doc_names,
                    query.chat_history,
                    query.database_name,
                    query.prompt_type,
                ):
                    str_chunk = chunk if isinstance(chunk, str) else str(chunk)
                    full_response += str_chunk
                    yield str_chunk

                success = True

            except Exception as e:
                logger.error("Error in streaming pipeline: %s", e, exc_info=True)
                yield f"\n[ERROR] {e}"
            
            finally:
                if success and query.user_id is not None:
                    background_tasks.add_task(increment_user_quota, query.user_id)

    return StreamingResponse(event_stream(), media_type="text/plain")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/get-log")
async def get_log():
    import glob
    log_files = glob.glob("logs/app-*.log")
    if not log_files:
        return FileResponse(LOG_FILE)  # Fallback to the default log file
    # Return the most recently modified log file
    latest_log = max(log_files, key=os.path.getmtime)
    return FileResponse(latest_log)
