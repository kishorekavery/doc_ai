import numpy as np
import re
import json
from typing import List, Dict, Tuple
from src.db import get_db_pool
from src.config import SCHEMA, DB_NAME, get_logger

logger = get_logger(__name__)

class ChatMemory:
    FOLLOWUP_WORDS = {
        "yes", "ok", "continue", "more", "tell me more",
        "again", "why", "how"
    }
    PRONOUN_WORDS = {"it", "that", "this", "those", "they", "them"}

    def __init__(
        self,
        session_id: str = "default",
        llm_service=None,
        short_term_limit: int = 10,
        similarity_threshold: float = 0.65,
    ):
        self.session_id = session_id
        if llm_service is None:
            from src.services import LLMService
            llm_service = LLMService()
        self.llm = llm_service
        self.short_term_limit = short_term_limit
        self.similarity_threshold = similarity_threshold

    def normalize(self, text: str) -> str:
        text = text.lower()
        text = re.sub(r"[^\w\s]", "", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    async def _embed(self, text: str) -> str:
        # returns vector string representation suitable for pgvector insetion
        emb = await self.llm.abedrock_embedding(text) if hasattr(self.llm, "abedrock_embedding") else self.llm.bedrock_embedding(text)
        return "[" + ",".join(map(str, emb)) + "]"

    async def setup_tables(self):
        pool = await get_db_pool()
        if not pool:
            logger.error("DB pool is not available. Skipping setup_tables.")
            return
        async with pool.acquire() as conn:
            await conn.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA};")
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            
            await conn.execute(f"""
                CREATE TABLE IF NOT EXISTS {SCHEMA}.user_memories (
                    id BIGSERIAL PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    content TEXT NOT NULL,
                    embedding vector(1024) NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
            """)
            await conn.execute(f"""
                CREATE INDEX IF NOT EXISTS user_memories_embedding_idx 
                ON {SCHEMA}.user_memories 
                USING hnsw (embedding vector_cosine_ops);
            """)
            await conn.execute(f"""
                CREATE INDEX IF NOT EXISTS user_memories_session_id_idx 
                ON {SCHEMA}.user_memories (session_id);
            """)

            await conn.execute(f"""
                CREATE TABLE IF NOT EXISTS {SCHEMA}.chat_history (
                    id BIGSERIAL PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    message_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
            """)
            await conn.execute(f"""
                CREATE INDEX IF NOT EXISTS chat_history_session_id_idx 
                ON {SCHEMA}.chat_history (session_id);
            """)

    async def add_user(self, text: str):
        pool = await get_db_pool()
        if not pool: return
        async with pool.acquire() as conn:
            # Insert into chat history
            await conn.execute(f"""
                INSERT INTO {SCHEMA}.chat_history (session_id, message_type, content)
                VALUES ($1, 'user', $2);
            """, self.session_id, text)

            # Insert into long term user memory if not a duplicate
            emb_str = await self._embed(text)
            
            # Simple deduplication check via distance
            dup = await conn.fetchval(f"""
                SELECT 1-(embedding <=> $1::vector) AS similarity
                FROM {SCHEMA}.user_memories
                WHERE session_id = $2
                ORDER BY embedding <=> $1::vector ASC
                LIMIT 1;
            """, emb_str, self.session_id)

            if not dup or dup < 0.95:
                await conn.execute(f"""
                    INSERT INTO {SCHEMA}.user_memories (session_id, content, embedding)
                    VALUES ($1, $2, $3::vector);
                """, self.session_id, text, emb_str)

    async def add_assistant(self, text: str):
        pool = await get_db_pool()
        if not pool: return
        async with pool.acquire() as conn:
            await conn.execute(f"""
                INSERT INTO {SCHEMA}.chat_history (session_id, message_type, content)
                VALUES ($1, 'assistant', $2);
            """, self.session_id, text)

    async def short_term(self) -> List[Dict]:
        pool = await get_db_pool()
        if not pool: return []
        async with pool.acquire() as conn:
            rows = await conn.fetch(f"""
                SELECT message_type, content
                FROM {SCHEMA}.chat_history
                WHERE session_id = $1
                ORDER BY created_at DESC
                LIMIT $2;
            """, self.session_id, self.short_term_limit)

        return [{"role": r["message_type"], "content": r["content"]} for r in reversed(rows)]

    async def long_term(self, query: str, k: int = 5) -> List[Dict]:
        emb_str = await self._embed(query)
        pool = await get_db_pool()
        if not pool: return []
        async with pool.acquire() as conn:
            rows = await conn.fetch(f"""
                SELECT content, 1-(embedding <=> $1::vector) AS similarity
                FROM {SCHEMA}.user_memories
                WHERE session_id = $2 
                  AND 1-(embedding <=> $1::vector) >= $3
                ORDER BY embedding <=> $1::vector ASC
                LIMIT $4;
            """, emb_str, self.session_id, self.similarity_threshold, k)

        return [{"role": "user", "content": r["content"], "similarity": r["similarity"]} for r in rows]

    def is_followup(self, query: str) -> bool:
        q = self.normalize(query)
        if q in self.FOLLOWUP_WORDS:
            return True

        tokens = q.split()
        if any(t in self.PRONOUN_WORDS for t in tokens):
            return True

        if len(tokens) <= 3:
            return True

        return False

    async def _followup_context(self, query: str) -> Tuple[str, str, str]:
        short_mem = await self.short_term()
        last_user = ""
        last_assistant = ""
        for m in reversed(short_mem):
            if m["role"] == "assistant" and not last_assistant:
                last_assistant = m["content"]
            if m["role"] == "user" and not last_user:
                last_user = m["content"]
            if last_user and last_assistant:
                break

        long_mem = await self.long_term(query, k=1)
        long_text = long_mem[0]["content"] if long_mem else ""

        return last_user, last_assistant, long_text

    async def rewrite_query(self, query: str) -> str:
        if not self.is_followup(query):
            return query

        last_user, last_assistant, long_mem = await self._followup_context(query)
        prompt = f"""
Rewrite the follow-up query into a standalone technical question.

Previous question:
{last_user}

Assistant response:
{last_assistant}

Relevant memory:
{long_mem}

Follow-up query:
{query}

Return only the rewritten query.
"""
        new_query = self.llm.openai_invoke(prompt)
        # Fall back to the raw query if the LLM fails to rewrite it
        if not new_query or new_query.startswith("[ERROR]"):
            return query
        return new_query
    async def build_context(self, query: str) -> str:
        short = await self.short_term()
        long = await self.long_term(query, k=5)
        
        # Format recent history
        recent_history = "\n".join([f"{m['role'].upper()}: {m['content']}" for m in short])

        seen = set()
        unique_queries = []

        for msg in short + long:
            if msg["role"] != "user":
                continue
            norm = self.normalize(msg["content"])
            if norm not in seen:
                seen.add(norm)
                unique_queries.append(msg["content"])

        queries = "\n".join(unique_queries[-5:])
        
        # Just return the most relevant semantic matches.
        clusters = "\n".join([m["content"] for m in long][:3]) 

        return f"""
Recent Conversation:
{recent_history}

Relevant Past Queries:
{queries}

Long-Term Knowledge:
{clusters}
"""

    async def clear(self):
        pool = await get_db_pool()
        if not pool: return
        async with pool.acquire() as conn:
            await conn.execute(f"DELETE FROM {SCHEMA}.user_memories WHERE session_id = $1", self.session_id)
            await conn.execute(f"DELETE FROM {SCHEMA}.chat_history WHERE session_id = $1", self.session_id)
