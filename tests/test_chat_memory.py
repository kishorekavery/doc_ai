import pytest
import numpy as np
from unittest.mock import MagicMock

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.utils.experimental_memory.chat_memory import ChatMemory

@pytest.fixture
def mock_llm():
    """Provides a mocked LLMService that returns deterministic vectors and dummy text."""
    llm = MagicMock()
    
    def dummy_embed(text):
        # Generate a deterministic vector based on string hash for consistent similarity testing
        seed_value = abs(hash(text)) % (2**32)
        np.random.seed(seed_value)
        vec = np.random.rand(1024).astype(np.float32)
        
        # Normalize the vector for cosine similarity 
        # (This simulates how text embeddings usually behave on unit circle)
        vec /= np.linalg.norm(vec)
        return vec.tolist()
        
    llm.bedrock_embedding.side_effect = dummy_embed
    llm.bedrock_invoke.return_value = "Mocked LLM Rewrite"
    return llm

def test_initialization(mock_llm):
    """Test standard initialization."""
    memory = ChatMemory(llm_service=mock_llm, embedding_dim=1024)
    assert len(memory.memory) == 0
    assert memory.index.ntotal == 0
    assert memory.summary == ""
    assert len(memory.long_term_clusters) == 0

def test_add_messages_and_duplicates(mock_llm):
    """Test adding messages and the de-duplication logic."""
    memory = ChatMemory(llm_service=mock_llm, embedding_dim=1024)
    
    msg1 = "Hello, what is the status of the pump?"
    msg2 = "The pump is running normally."
    
    memory.add_user(msg1)
    memory.add_assistant(msg2)
    
    assert len(memory.memory) == 2
    assert memory.index.ntotal == 2
    assert memory.memory[0]["role"] == "user"
    assert memory.memory[1]["role"] == "assistant"
    
    # Try adding the exact same user message, it should be flagged as duplicate
    memory.add_user(msg1)
    assert len(memory.memory) == 2  # Length should still be 2
    assert memory.index.ntotal == 2

def test_short_term_memory(mock_llm):
    """Test retrieval of short-term history window."""
    memory = ChatMemory(llm_service=mock_llm, embedding_dim=1024, short_term_limit=3)
    
    # Add 5 distinct messages
    for i in range(5):
        memory.add_user(f"Message {i}")
        
    assert len(memory.memory) == 5
    short = memory.short_term()
    assert len(short) == 3
    assert short[0]["content"] == "Message 2"
    assert short[2]["content"] == "Message 4"

def test_is_followup_detection(mock_llm):
    """Test the heuristic for detecting follow-up queries."""
    memory = ChatMemory(llm_service=mock_llm, embedding_dim=1024)
    
    # Should trigger on FOLLOWUP_WORDS ("why")
    assert memory.is_followup("Why?") == True
    
    # Should trigger on PRONOUN_WORDS ("it")
    assert memory.is_followup("How do I fix it?") == True
    
    # Should trigger on short queries (<= 3 words)
    assert memory.is_followup("Fix pump") == True
    
    # Should NOT trigger on long standalone queries
    assert memory.is_followup("What is the proper procedure to replace the hydraulic valve?") == False

def test_rewrite_query(mock_llm):
    """Test that follow-ups invoke the LLM rewriter and standalone queries bypass it."""
    memory = ChatMemory(llm_service=mock_llm, embedding_dim=1024)
    memory.add_user("What is the temperature limit for the motor?")
    memory.add_assistant("The limit is 90C.")
    
    # Follow-up keyword 'why' -> triggers BEDROCK INVOKE
    rewritten = memory.rewrite_query("why?")
    assert rewritten == "Mocked LLM Rewrite"
    
    # Standalone query -> skips BEDROCK INVOKE
    standalone = memory.rewrite_query("How to replace the valve?")
    assert standalone == "How to replace the valve?"

def test_build_context(mock_llm):
    """Test context string generation for the RAG prompt."""
    memory = ChatMemory(llm_service=mock_llm, embedding_dim=1024)
    memory.add_user("Test question about pump")
    memory.add_assistant("Test answer about standard operation")
    
    # Context should include distinct queries
    context = memory.build_context("Test query")
    
    assert "Test question about pump" in context
    assert "Relevant Past Queries" in context
    assert "Long-Term Knowledge" in context

def test_clear_memory(mock_llm):
    """Test memory clear reset."""
    memory = ChatMemory(llm_service=mock_llm, embedding_dim=1024)
    memory.add_user("A test string")
    assert memory.index.ntotal == 1
    
    memory.clear()
    assert len(memory.memory) == 0
    assert memory.index.ntotal == 0
    assert len(memory.metadata) == 0
    assert len(memory.long_term_clusters) == 0
