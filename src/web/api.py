import os

# Disable metrics/logs to prevent connection errors to default 4318 port
os.environ["OTEL_METRICS_EXPORTER"] = "none"
os.environ["OTEL_LOGS_EXPORTER"] = "none"

from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel

from src.config import get_logger
from src.services import process_query
from src.utils import ChatMemory

logger = get_logger(__name__)

LOG_FILE = "logs/app.log"


class SessionMemoryStore:
    """Per-session ChatMemory instances, created lazily on first use."""

    def __init__(self) -> None:
        self._store: dict[str, ChatMemory] = {}

    def get(self, session_id: str) -> ChatMemory:
        if session_id not in self._store:
            self._store[session_id] = ChatMemory(session_id=session_id)
        return self._store[session_id]


memory_store = SessionMemoryStore()


class Query(BaseModel):
    user_input: str
    doc_names: List[str] = []
    database_name: str
    tag: str
    session_id: Optional[str] = "default_session"
    thread_id: Optional[str] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Set up tables for pgvector ChatMemory
    await ChatMemory().setup_tables()
    logger.info("Memory database tables setup completed on startup.")
    yield


app = FastAPI(title="RAG Chat API with Phoenix Tracing", lifespan=lifespan)


@app.post("/query")
async def query_endpoint(query: Query):
    session_id = query.thread_id or query.session_id or "default_session"
    logger.info(
        "Received query: %s for docs=%s db=%s tag=%s session=%s",
        query.user_input,
        query.doc_names,
        query.database_name,
        query.tag,
        session_id,
    )

    memory = memory_store.get(session_id)

    async def event_stream():
        full_response = ""
        try:
            async for chunk in process_query(
                query.user_input,
                query.doc_names,
                memory,
                query.database_name,
                query.tag,
            ):
                # Ensure each chunk is a str for StreamingResponse
                str_chunk = chunk if isinstance(chunk, str) else str(chunk)
                full_response += str_chunk
                yield str_chunk

            # Save the query and assistant response to memory AFTER generating
            await memory.add_user(query.user_input)
            await memory.add_assistant(full_response)

        except Exception as e:
            logger.error("Error in streaming pipeline: %s", e, exc_info=True)
            # Propagate an error marker to the client
            yield f"\n[ERROR] {e}"

    return StreamingResponse(event_stream(), media_type="text/plain")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/get-log")
async def get_log():
    return FileResponse(LOG_FILE)
