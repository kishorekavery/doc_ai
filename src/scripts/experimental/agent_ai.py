# import os
# import aiosqlite
# import logging
# from typing import Dict, Any, List, Optional
# from pydantic import BaseModel
# from langgraph.graph import StateGraph
# from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
# import asyncio

# from src.features.chat.service import process_query

# # === Logging Setup ===
# logger = logging.getLogger(__name__)

# # === LangGraph State ===
# class QueryState(BaseModel):
#     query: str
#     doc_name: Optional[List[str]] = []
#     chat_history: Optional[List[str]] = []
#     db_name: Optional[str] = None
#     tag : str = None
#     result: Optional[str] = None

# # === Query Node Function ===
# async def process_query_tool(state: QueryState) -> Dict[str, Any]:
#     query = state.query
#     doc_name = state.doc_name or []
#     chat_history = state.chat_history or []
#     db_name = state.db_name
#     tag = state.tag

#     logger.info(f"Input query: {query}")

#     output_text = await process_query(query, doc_name, chat_history, db_name,tag)
#     chunk_lis = []
#     for chunk in output_text:
#         chunk_lis.append(chunk)
#     chunks = "".join(chunk_lis)
#     updated_history = chat_history + [f"User: {query}", f"AI: {chunks}"]
#     return {"result": chunk, "chat_history": updated_history}

# # === LangGraph Creation ===
# def create_graph() -> StateGraph:
#     graph = StateGraph(QueryState)
#     graph.add_node("process_query", process_query_tool)
#     graph.set_entry_point("process_query")
#     graph.set_finish_point("process_query")
#     return graph

# # === LangGraph Compile Factory ===
# async def compile_graph() -> Any:
#     conn = await aiosqlite.connect("graph_memory.sqlite", check_same_thread=False)
#     checkpointer = AsyncSqliteSaver(conn)
#     graph = create_graph()
#     return graph.compile(checkpointer=checkpointer)

# # === Agent ===
# async def agent(query: str, doc_name: List[str], db_name: str, tag:str, thread_id: str):
#     app = await compile_graph()
#     input_state = {
#         "query": query,
#         "doc_name": doc_name,
#         "db_name": db_name,
#         "tag": tag
#     }
#     configure = {"configurable": {"thread_id": thread_id}}

    
#     async for token, metadata in app.astream(
#         input_state, config=configure, stream_mode=["messages"]
#     ):
#         print(metadata)
#         # if metadata[1]["langgraph_node"] == "finalize_response":
#         #         chunk = metadata[0].content
#         #         yield chunk
#         #         full_res += chunk 
#         yield metadata[0].content