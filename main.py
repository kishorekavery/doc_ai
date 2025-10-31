from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse, PlainTextResponse
from pydantic import BaseModel
from typing import List
from retriver.chat import process_query
from llm_inv.log import get_logger

logger = get_logger(__name__)
app = FastAPI()

class Query(BaseModel):
    user_input: str
    doc_names: List[str] = [] 
    database_name : str
    tag : str

from fastapi.responses import StreamingResponse

@app.post("/query")
async def query_endpoint(query: Query):
    logger.info(f"Received query: {query.user_input} for docs {query.doc_names}")
    try:
        async def event_stream():
            async for chunk in process_query(
                query.user_input,
                query.doc_names,
                [],  # chat_history (empty for now)
                query.database_name,
                query.tag,
            ):
                yield chunk

        return StreamingResponse(event_stream(), media_type="text/plain")

    except Exception as e:
        logger.error(f"Error processing query: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"An error occurred: {str(e)}")

