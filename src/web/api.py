import os

# Disable metrics/logs to prevent connection errors to default 4318 port
os.environ["OTEL_METRICS_EXPORTER"] = "none"
os.environ["OTEL_LOGS_EXPORTER"] = "none"

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel
from typing import List, Optional

from src.services.chat.service import process_query
from src.config.log import get_logger
from src.utils.experimental_memory.chat_memory import ChatMemory

logger = get_logger(__name__)

app = FastAPI(title="RAG Chat API with Phoenix Tracing")

# Global memory store per session
memory_store = {}

def get_memory(session_id: str) -> ChatMemory:
    if session_id not in memory_store:
        memory_store[session_id] = ChatMemory(session_id=session_id)
    return memory_store[session_id]

@app.on_event("startup")
async def startup_event():
    # Setup tables for pgvector ChatMemory
    from src.utils.experimental_memory.chat_memory import ChatMemory
    mem = ChatMemory()
    await mem.setup_tables()
    logger.info("Memory database tables setup completed on startup.")

class Query(BaseModel):
    user_input: str
    doc_names: List[str] = []
    database_name: str
    tag: str
    session_id: Optional[str] = "default_session"
    thread_id: Optional[str] = None
@app.post("/query")
async def query_endpoint(query: Query):
    session_id = query.thread_id or query.session_id or "default_session"
    logger.info(
        "Received query: %s for docs=%s db=%s tag=%s session=%s",
        query.user_input,
        query.doc_names,
        query.database_name,
        query.tag,
        session_id
    )

    memory = get_memory(session_id)


    async def event_stream():
        full_response = ""
        try:
            # process_query is your async generator with tracing
            async for chunk in process_query(
                query.user_input,
                query.doc_names,
                memory,
                query.database_name,
                query.tag
            ):
                # Ensure each chunk is bytes/str for StreamingResponse
                if isinstance(chunk, str):
                    full_response += chunk
                    yield chunk
                else:
                    str_chunk = str(chunk)
                    full_response += str_chunk
                    yield str_chunk
            
            # Save the query and assistant response to memory AFTER generating
            await memory.add_user(query.user_input)
            await memory.add_assistant(full_response)
            
        except Exception as e:
            logger.error("Error in streaming pipeline: %s", e, exc_info=True)
            # Optional: propagate an error marker to client
            yield f"\n[ERROR] {e}"

    return StreamingResponse(event_stream(), media_type="text/plain")

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/get-log")
async def get_log():
    log_file = "logs/app.log"
    if not log_file or not isinstance(log_file, str):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(log_file)
