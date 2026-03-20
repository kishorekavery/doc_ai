# import asyncpg
# import json
# from typing import List, Optional, Any
# from langchain_core.chat_history import BaseChatMessageHistory
# from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
# from langchain_core.vectorstores import VectorStore
# from langchain_core.embeddings import Embeddings
# from langchain_core.documents import Document

# from src.services.llm.llm_service import LLMService
# from src.db.postgres import get_postgres_connection
# from src.config.settings import DB_NAME, SCHEMA
# from src.config.log import get_logger

# logger = get_logger(__name__)

# class AsyncPostgresChatMessageHistory(BaseChatMessageHistory):
#     """
#     Async implementation of chat message history using PostgreSQL.
#     """
#     def __init__(self, session_id: str, db_name: str = DB_NAME):
#         self.session_id = session_id
#         self.db_name = db_name

#     async def get_messages(self) -> List[BaseMessage]:
#         """Retrieve messages from the database."""
#         conn = await get_postgres_connection(self.db_name)
#         if not conn:
#             return []
#         try:
#             rows = await conn.fetch(f"""
#                 SELECT message_type, content
#                 FROM {SCHEMA}.chat_history
#                 WHERE session_id = $1
#                 ORDER BY created_at ASC;
#             """, self.session_id)
            
#             messages = []
#             for row in rows:
#                 if row['message_type'] == 'human':
#                     messages.append(HumanMessage(content=row['content']))
#                 elif row['message_type'] == 'ai':
#                     messages.append(AIMessage(content=row['content']))
#             return messages
#         except Exception as e:
#             logger.error(f"Error retrieving chat history: {e}")
#             return []
#         finally:
#             await conn.close()
            
#     # Sync method required by BaseChatMessageHistory, but we can't fully support it without blocking.
#     # We will rely on the async version `get_messages` mainly.
#     @property
#     def messages(self) -> List[BaseMessage]:
#         # Using a sync wrapper around async call might need a running loop or new loop.
#         # Ideally, we should use the async interface. 
#         # For now returning empty to satisfy abstract property if accessed via sync property.
#         # But we will expose `get_messages` for async usage.
#         return []

#     async def add_message(self, message: BaseMessage) -> None:
#         """Add a message to the history."""
#         conn = await get_postgres_connection(self.db_name)
#         if not conn:
#             return
        
#         msg_type = "human" if isinstance(message, HumanMessage) else "ai"
        
#         try:
#             await conn.execute(f"""
#                 INSERT INTO {SCHEMA}.chat_history (session_id, message_type, content)
#                 VALUES ($1, $2, $3);
#             """, self.session_id, msg_type, message.content)
#         except Exception as e:
#             logger.error(f"Error adding message: {e}")
#         finally:
#             await conn.close()

#     def clear(self) -> None:
#         """Clear session memory."""
#         # Async clear
#         raise NotImplementedError("Use a clear_async method")

#     async def clear_async(self) -> None:
#         conn = await get_postgres_connection(self.db_name)
#         if not conn:
#             return
#         try:
#             await conn.execute(f"DELETE FROM {SCHEMA}.chat_history WHERE session_id = $1", self.session_id)
#         finally:
#             await conn.close()

# class AsyncPGVectorStore(VectorStore):
#     """
#     Async wrapper for pgvector storage implementing LangChain VectorStore interface.
#     """
#     def __init__(self, db_name: str, embedding_service: LLMService):
#         self.db_name = db_name
#         self.embedding_service = embedding_service

#     @property
#     def embeddings(self) -> Optional[Embeddings]:
#         return None  # We use internal service

#     async def aadd_texts(
#         self,
#         texts: List[str],
#         metadatas: Optional[List[dict]] = None,
#         **kwargs: Any,
#     ) -> List[str]:
#         """Add texts to the vector store."""
#         conn = await get_postgres_connection(self.db_name)
#         if not conn:
#             return []
        
#         ids = []
#         try:
#             for text in texts:
#                 embedding = await self.embedding_service.abedrock_embedding(text)
#                 # We assume session_id is passed in kwargs or metadatas for now using 'session_id' key
#                 session_id = metadatas[0].get("session_id", "default") if metadatas else "default"
                
#                 row = await conn.fetchrow(f"""
#                     INSERT INTO {SCHEMA}.user_memories (session_id, content, embedding)
#                     VALUES ($1, $2, $3)
#                     RETURNING id;
#                 """, session_id, text, embedding)
#                 ids.append(str(row['id']))
#         except Exception as e:
#             logger.error(f"Error adding texts to vector store: {e}")
#         finally:
#             await conn.close()
#         return ids

#     async def asimilarity_search(
#         self, query: str, k: int = 4, **kwargs: Any
#     ) -> List[Document]:
#         """Return docs most similar to query."""
#         embedding = await self.embedding_service.abedrock_embedding(query)
#         conn = await get_postgres_connection(self.db_name)
#         if not conn:
#             return []
        
#         session_id = kwargs.get("filter", {}).get("session_id")
        
#         try:
#             if session_id:
#                 sql = f"""
#                     SELECT content, session_id
#                     FROM {SCHEMA}.user_memories
#                     WHERE session_id = $1
#                     ORDER BY embedding <=> $2
#                     LIMIT $3;
#                 """
#                 params = [session_id, embedding, k]
#             else:
#                  sql = f"""
#                     SELECT content, session_id
#                     FROM {SCHEMA}.user_memories
#                     ORDER BY embedding <=> $1
#                     LIMIT $2;
#                 """
#                  params = [embedding, k]

#             rows = await conn.fetch(sql, *params)
            
#             return [
#                 Document(page_content=row['content'], metadata={"session_id": row['session_id']}) 
#                 for row in rows
#             ]
#         except Exception as e:
#             logger.error(f"Error searching vector store: {e}")
#             return []
#         finally:
#             await conn.close()

#     # Required abstract methods stub
#     def add_texts(self, texts, metadatas=None, **kwargs):
#         raise NotImplementedError("Use async add_texts")
        
#     def similarity_search(self, query, k=4, **kwargs):
#         raise NotImplementedError("Use async similarity_search")

#     @classmethod
#     def from_texts(cls, texts, embedding, metadatas=None, **kwargs):
#         raise NotImplementedError("Not supported")


# class MemoryManager:
#     """
#     Manages long-term and short-term user memory using PostgreSQL and pgvector.
#     Exposes LangChain compatible memory objects.
#     """

#     def __init__(self, db_name: str = DB_NAME):
#         self.db_name = db_name
#         self.llm = LLMService()
#         self.vector_store = AsyncPGVectorStore(db_name, self.llm)

#     async def setup(self) -> None:
#         """Initialize database tables and extensions."""
#         conn = await get_postgres_connection(self.db_name)
#         if not conn:
#             logger.error("Failed to connect to database for memory setup.")
#             return

#         logger.info(f"Starting memory setup for database: {self.db_name}, schema: {SCHEMA}")

#         try:
#             async with conn.transaction():
#                 await conn.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA};")
#                 await conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
                
#                 # Long-term memory table
#                 await conn.execute(f"""
#                     CREATE TABLE IF NOT EXISTS {SCHEMA}.user_memories (
#                         id BIGSERIAL PRIMARY KEY,
#                         session_id TEXT NOT NULL,
#                         content TEXT NOT NULL,
#                         embedding vector(1024) NOT NULL,
#                         created_at TIMESTAMPTZ NOT NULL DEFAULT now()
#                     );
#                 """)
                
#                 await conn.execute(f"""
#                     CREATE INDEX IF NOT EXISTS user_memories_embedding_idx 
#                     ON {SCHEMA}.user_memories 
#                     USING hnsw (embedding vector_cosine_ops);
#                 """)
                
#                 await conn.execute(f"""
#                     CREATE INDEX IF NOT EXISTS user_memories_session_id_idx 
#                     ON {SCHEMA}.user_memories (session_id);
#                 """)

#                 # Short-term chat history table
#                 await conn.execute(f"""
#                     CREATE TABLE IF NOT EXISTS {SCHEMA}.chat_history (
#                         id BIGSERIAL PRIMARY KEY,
#                         session_id TEXT NOT NULL,
#                         message_type TEXT NOT NULL, -- 'human' or 'ai'
#                         content TEXT NOT NULL,
#                         created_at TIMESTAMPTZ NOT NULL DEFAULT now()
#                     );
#                 """)
                
#                 await conn.execute(f"""
#                     CREATE INDEX IF NOT EXISTS chat_history_session_id_idx 
#                     ON {SCHEMA}.chat_history (session_id);
#                 """)

#             logger.info("Memory database setup completed successfully.")
#         except Exception as e:
#             logger.error(f"Error during memory setup: {e}", exc_info=True)
#         finally:
#             await conn.close()

#     def get_chat_history(self, session_id: str) -> AsyncPostgresChatMessageHistory:
#         """Get the chat history object for a session."""
#         return AsyncPostgresChatMessageHistory(session_id, self.db_name)

#     def get_vector_store(self) -> AsyncPGVectorStore:
#         """Get the vector store object."""
#         return self.vector_store
