import os
import asyncio
from session_manager import AsyncPGMemoryVectorStore

store = AsyncPGMemoryVectorStore()
# async def demo():
#     store = AsyncPGMemoryVectorStore()
#     await store.start()
#     try:
#         await store.setup()

#         sid = "demo-session"
#         mid = await store.insert_memory(sid, "User wants session memory + pgvector + HF embeddings.", "summary")
#         print("inserted:", mid)

#         hits = await store.search(sid, "How to retrieve session memory?", k=3)
#         print("hits",hits)
#     finally:
#         await store.stop()


# if __name__ == "__main__":
#     asyncio.run(demo())

async def summarize_history(store, session_id, history):
    history = "\n".join(history)
    await store.insert_memory(session_id, history, "summary")
    print("Summary inserted")


