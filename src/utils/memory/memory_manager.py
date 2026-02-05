#library imports
import asyncio
import os
from typing import List, Tuple
from urllib.parse import quote_plus
from langchain_openai import ChatOpenAI
import asyncpg
from pgvector.asyncpg import register_vector
from sentence_transformers import SentenceTransformer
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.services.utils.base import BaseUserMemory
from src.services.config.settings import DB_HOST, DB_PORT, DB_USERNAME, DB_PASSWORD

#models 
EMODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"  # 384 dimss
MODEL_NAME = "gpt-5-nano" # gpt_low_level_model

#database connection
host = DB_HOST
port = DB_PORT
db = "apollo"
user = DB_USERNAME
pwd = DB_PASSWORD
sslmode = "disable"

PG_DSN = (
    f"postgresql://{quote_plus(user)}:{quote_plus(pwd)}@{host}:{port}/{db}"
    f"?sslmode={quote_plus(sslmode)}"
)

class HybridMemoryManager:
    def __init__(self, dsn: str = PG_DSN, language_model_name: str = MODEL_NAME, embedding_model_name: str = EMODEL_NAME):
        self.dsn = dsn
        self.language_model = ChatOpenAI(model_name=language_model_name)
        self.embedding_model = SentenceTransformer(embedding_model_name)
        self.pool: asyncpg.Pool | None = None

    async def start(self) -> None:
        async def _init_conn(conn: asyncpg.Connection):
            # Register vector type + adapters for this connection [web:32]
            await register_vector(conn)

        self.pool = await asyncpg.create_pool(dsn=self.dsn, min_size=1, max_size=10, init=_init_conn)

    async def stop(self) -> None:
        if self.pool:
            await self.pool.close()
            self.pool = None

    async def _embed(self, text: str) -> List[float]:
        emb = await asyncio.to_thread(self.embedding_model.encode, [text], normalize_embeddings=True)
        return emb[0].tolist()

    async def setup(self) -> None:
        assert self.pool is not None
        async with self.pool.acquire() as conn:
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")  # [web:32]
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS long_term_user_memory (
                  id BIGSERIAL PRIMARY KEY,
                  session_id TEXT NOT NULL,
                  memory_type TEXT NOT NULL DEFAULT 'summary',
                  content TEXT NOT NULL,
                  embedding vector(384) NOT NULL,
                  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                );
                """
            )

            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS document_memory (
                id BIGSERIAL PRIMARY KEY,
                session_id TEXT NOT NULL,
                memory_type TEXT NOT NULL DEFAULT 'summary',
                content TEXT NOT NULL,
                embedding vector(384) NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
                """
            )
            await conn.execute(
                """
                CREATE INDEX IF NOT EXISTS session_memory_embedding_ivfflat
                ON session_memory
                USING ivfflat (embedding vector_cosine_ops)
                WITH (lists = 100);
                """
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS session_memory_session_id_idx ON session_memory(session_id);"
            )

    async def insert_memory(self, session_id: str, content: str, memory_type: str = "summary") -> int:
        assert self.pool is not None
        emb = await self._embed(content)
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO session_memory (session_id, memory_type, content, embedding)
                VALUES ($1, $2, $3, $4)
                RETURNING id;
                """,
                session_id,
                memory_type,
                content,
                emb,
            )
            return int(row["id"])
    
    async def insert_summarized_memory(self, session_id: str, content: str, memory_type: str = "summarized") -> int:
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT content
                FROM session_memory
                WHERE session_id = $1
                """,
                session_id,
            )
        assert self.pool is not None
        emb = await self._embed(content)
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO long_term_user_memory (session_id, memory_type, content, embedding)
                VALUES ($1, $2, $3, $4)
                RETURNING id;
                """,
                session_id,
                memory_type,
                content,
                emb,
            )
            return int(row["id"])

    async def search(self, session_id: str, query: str, k: int = 5) -> List[Tuple[int, str, float]]:
        assert self.pool is not None
        qemb = await self._embed(query)
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, content, (embedding <=> $1) AS cosine_distance
                FROM session_memory
                WHERE session_id = $2
                ORDER BY embedding <=> $1
                LIMIT $3;
                """,
                qemb,
                session_id,
                k,
            )
            return [(int(r["id"]), r["content"], float(r["cosine_distance"])) for r in rows]


#---------------------------------------------------------------------------------------------------------------------
# import asyncio
# from typing import List, Tuple
# import os
# from urllib.parse import quote_plus
# import psycopg
# from pgvector.psycopg import register_vector_async
# from sentence_transformers import SentenceTransformer
# import sys
# sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# from config.settings import DB_HOST, DB_PORT, DB_USERNAME, DB_PASSWORD

# MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"  # 384 dims
# from dotenv import load_dotenv

# load_dotenv()  

# host = DB_HOST
# port = DB_PORT
# db   = "apollo"
# user = DB_USERNAME 
# pwd  = DB_PASSWORD
# sslmode = "disable"

# # URI DSN (recommended)
# PG_DSN = (
#     f"postgresql://{quote_plus(user)}:{quote_plus(pwd)}@{host}:{port}/{db}"
#     f"?sslmode={quote_plus(sslmode)}"
# )
# class AsyncMemoryVectorStore:
#     def __init__(self, dsn: str, model_name: str = MODEL_NAME):
#         self.dsn = dsn
#         self.model = SentenceTransformer(model_name)

#     async def _embed(self, text: str) -> List[float]:
#         # Offload sync embedding to a worker thread to keep asyncio responsive
#         emb = await asyncio.to_thread(self.model.encode, [text], normalize_embeddings=True)
#         return emb[0].tolist()

#     async def setup(self) -> None:
#         conn = await psycopg.AsyncConnection.connect(self.dsn)
#         try:
#             await register_vector_async(conn)  # required for pgvector types [web:32][web:36]
#             async with conn.cursor() as cur:
#                 await cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
#                 await cur.execute(
#                     """
#                     CREATE TABLE IF NOT EXISTS session_memory (
#                       id BIGSERIAL PRIMARY KEY,
#                       session_id TEXT NOT NULL,
#                       memory_type TEXT NOT NULL DEFAULT 'summary',
#                       content TEXT NOT NULL,
#                       embedding vector(384) NOT NULL,
#                       created_at TIMESTAMPTZ NOT NULL DEFAULT now()
#                     );
#                     """
#                 )
#                 await cur.execute(
#                     """
#                     CREATE INDEX IF NOT EXISTS session_memory_embedding_ivfflat
#                     ON session_memory
#                     USING ivfflat (embedding vector_cosine_ops)
#                     WITH (lists = 100);
#                     """
#                 )
#                 await cur.execute(
#                     "CREATE INDEX IF NOT EXISTS session_memory_session_id_idx ON session_memory(session_id);"
#                 )
#             await conn.commit()
#         finally:
#             await conn.close()

#     async def insert_memory(self, session_id: str, content: str, memory_type: str = "summary") -> int:
#         emb = await self._embed(content)
#         conn = await psycopg.AsyncConnection.connect(self.dsn)
#         try:
#             await register_vector_async(conn)  # ensure vector adaptation 
#             async with conn.cursor() as cur:
#                 await cur.execute(
#                     """
#                     INSERT INTO session_memory (session_id, memory_type, content, embedding)
#                     VALUES (%s, %s, %s, %s)
#                     RETURNING id;
#                     """,
#                     (session_id, memory_type, content, emb),
#                 )
#                 row = await cur.fetchone()
#             await conn.commit()
#             return int(row[0])
#         finally:
#             await conn.close()

#     async def search(self, session_id: str, query: str, k: int = 5) -> List[Tuple[int, str, float]]:
#         qemb = await self._embed(query)
#         conn = await psycopg.AsyncConnection.connect(self.dsn)
#         try:
#             await register_vector_async(conn)  
#             async with conn.cursor() as cur:
#                 # cosine distance: smaller => more similar
#                 await cur.execute(
#                     """
#                     SELECT id, content, (embedding <=> %s) AS cosine_distance
#                     FROM session_memory
#                     WHERE session_id = %s
#                     ORDER BY embedding <=> %s
#                     LIMIT %s;
#                     """,
#                     (qemb, session_id, qemb, k),
#                 )
#                 rows = await cur.fetchall()
#             return [(int(r[0]), r[1], float(r[2])) for r in rows]
#         finally:
#             await conn.close()


