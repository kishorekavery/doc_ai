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

logger = get_logger(__name__)

app = FastAPI(title="RAG Chat API with Phoenix Tracing")

@app.on_event("startup")
async def startup_event():
    from src.services.chat.service import memory_manager
    await memory_manager.setup()
    logger.info("Memory manager setup completed on startup.")

class Query(BaseModel):
    user_input: str
    doc_names: List[str] = []
    database_name: str
    tag: str
    session_id: Optional[str] = "default_session"


@app.post("/query")
async def query_endpoint(query: Query):
    logger.info(
        "Received query: %s for docs=%s db=%s tag=%s",
        query.user_input,
        query.doc_names,
        query.database_name,
        query.tag,
    )

    async def event_stream():
        try:
            # process_query is your async generator with tracing
            async for chunk in process_query(
                query.user_input,
                query.doc_names,
                [],  # chat_history placeholder
                query.database_name,
                query.tag,
                session_id=query.session_id
            ):
                # Ensure each chunk is bytes/str for StreamingResponse
                if isinstance(chunk, str):
                    yield chunk
                else:
                    yield str(chunk)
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
