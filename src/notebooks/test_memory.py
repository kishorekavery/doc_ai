#!/usr/bin/env python
# coding: utf-8

# # Document Session Memory Management
# 
# This notebook prototypes the memory management strategy for the chat assistant. 
# It solves the problem of unlimited context growth by implementing a **Summarization Memory** approach.
# 
# **Goals:**
# 1. Store recent messages verbatim (Window buffer).
# 2. Summarize older messages to retain context (Summary buffer).
# 3. Combine both for the LLM context.

# In[ ]:


# Setup and Imports
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add project root to path for imports if needed
PROJECT_ROOT = Path(os.getcwd()).parents[0]
sys.path.append(str(PROJECT_ROOT))

from langchain_openai import ChatOpenAI
from langchain.memory import ConversationSummaryBufferMemory
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain
from langchain.schema import HumanMessage, AIMessage, SystemMessage

print("Libraries loaded.")


# In[ ]:


# Configuration
MODEL_NAME = os.getenv("MODEL_NAME", "gpt-4o")
MAX_TOKEN_LIMIT = 500  # Low limit for demonstration purposes

llm = ChatOpenAI(temperature=0, model_name=MODEL_NAME)

print(f"Using model: {MODEL_NAME}")


# In[ ]:


# Mock Database Simulation
# In a real app, this would be Redis or Postgres

class MockSessionDB:
    def __init__(self):
        self.history = {} # session_id -> list of messages
        self.summaries = {} # session_id -> summary string

    def load_history(self, session_id):
        return self.history.get(session_id, [])

    def save_history(self, session_id, messages):
        self.history[session_id] = messages

    def update_summary(self, session_id, summary):
        self.summaries[session_id] = summary

    def get_summary(self, session_id):
        return self.summaries.get(session_id, "")

db = MockSessionDB()


# In[ ]:


# Memory Manager Logic

class SessionMemoryManager:
    def __init__(self, session_id, llm, db):
        self.session_id = session_id
        self.db = db
        # Initialize LangChain SummaryBufferMemory
        self.memory = ConversationSummaryBufferMemory(
            llm=llm,
            max_token_limit=MAX_TOKEN_LIMIT,
            return_messages=True
        )

        # Load existing state
        self._load_state()

    def _load_state(self):
        """Hydrate memory from DB"""
        # Load raw history (recent messages)
        history_msgs = self.db.load_history(self.session_id)

        # Load existing moving summary
        current_summary = self.db.get_summary(self.session_id)

        # Set into Langchain memory
        self.memory.moving_summary_buffer = current_summary
        self.memory.chat_memory.messages = history_msgs

    def save_state(self):
        """Persist memory to DB"""
        # Get current summary
        summary = self.memory.moving_summary_buffer
        self.db.update_summary(self.session_id, summary)

        # Get current buffer messages
        messages = self.memory.chat_memory.messages
        self.db.save_history(self.session_id, messages)

    def add_interaction(self, user_input, ai_output):
        self.memory.save_context({"input": user_input}, {"output": ai_output})
        self.save_state()

    def get_context(self):
        """Get context to inject into Prompt"""
        # This runs the pruning/summarization logic if limit exceeded
        return self.memory.load_memory_variables({})['history']


# In[ ]:


# Simulation Run

session_id = "user_123_session"
manager = SessionMemoryManager(session_id, llm, db)

# 1. First interaction
print("--- Turn 1 ---")
user_q1 = "Hi, I am troubleshooting a hydraulic pump failure."
ai_a1 = "Hello. I can help with that. What specific symptoms are you observing?"

manager.add_interaction(user_q1, ai_a1)
print(f"Summary so far: {db.get_summary(session_id)}")
print(f"Buffer length: {len(db.load_history(session_id))}")

# 2. Second interaction (Longer to trigger summary)
print("\n--- Turn 2 ---")
user_q2 = "It is making a loud whining noise and the pressure is fluctuating wildy. " * 10 # Repeat to fill tokens
ai_a2 = "High noise and pressure fluctuation often indicate cavitation or aeration. Check the fluid level and suction strainer."

manager.add_interaction(user_q2, ai_a2)

# Check DB state
print(f"Summary so far: {db.get_summary(session_id)}")
print(f"Buffer length: {len(db.load_history(session_id))}")

# 3. Third Interaction
print("\n--- Turn 3 ---")
user_q3 = "I checked the strainer, it looks clean. What else?"
ai_a3 = "Check for air leaks in the suction line. Tighten all connections."

manager.add_interaction(user_q3, ai_a3)

# Verify Context Request
context = manager.get_context()
print("\n--- Context Sent to LLM ---")
print(context)

