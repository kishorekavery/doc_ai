import asyncio
import sys
from pathlib import Path

import requests
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import get_logger, TABLE_NAME, SCHEMA, API_URL
from src.db import get_postgres_connection

logger = get_logger(__name__)

# Configure Streamlit page
st.set_page_config(page_title="Chatbot", layout="centered")
st.title("💬 MaintWiz AI Assistant")

st.sidebar.title("🗄️ Settings")
db_name = st.sidebar.text_input("Database Name", value="apollo")


async def get_available_pdfs(db_name):
    conn = await get_postgres_connection(db_name)
    if conn is None:
        return []
    try:
        query = f"SELECT distinct(doc_name) from {SCHEMA}.{TABLE_NAME}"
        rows = await conn.fetch(query)
        return [row['doc_name'] for row in rows]
    except Exception as e:
        logger.debug(f"Database error while fetching available PDFs: {e}")
        return []
    finally:
        await conn.close()


@st.cache_data(ttl=300)
def fetch_available_pdfs_cached(db_name):
    """Cache the database call to prevent fetching on every single UI interaction."""
    return asyncio.run(get_available_pdfs(db_name))


# Sidebar for selecting PDFs
st.sidebar.title("📄 Select PDFs to Use")
doc_list = fetch_available_pdfs_cached(db_name)
selected_pdfs = st.sidebar.multiselect("Choose documents", doc_list)

tag = st.sidebar.multiselect("Choose method", ["document", "troubleshooting"])
logger.debug(tag)

# Initialize session state for chat messages
if "messages" not in st.session_state:
    st.session_state.messages = []

# Sidebar for session management
if st.sidebar.button("Clear Chat"):
    st.session_state.messages = []
    st.rerun()

# Display previous messages
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# User input handling
user_input = st.chat_input("Type your message...")

# Add an option to set a user ID to test the new Quota Limiter!
user_id_input = st.sidebar.number_input("User ID (Quota Testing)", min_value=0, value=1, step=1)
user_id = int(user_id_input) if user_id_input > 0 else None

if user_input:
    # Append user message to session state
    st.session_state.messages.append({"role": "user", "content": user_input})

    # Display user message
    with st.chat_message("user"):
        st.markdown(user_input)

    # Prepare API request payload
    payload = {
        "user_input": user_input,
        "doc_names": selected_pdfs,
        "database_name": db_name,
        "prompt_type": tag[0] if tag else "document",
        "user_id": user_id,
        "chat_history": st.session_state.messages[:-1]
    }

    # Stream API response using st.write_stream
    with st.chat_message("assistant"):
        status = st.status("Thinking...", state="running", expanded=True)

        status.update(label="Generating Response...")
        
        # Connect to the streaming API
        response = requests.post(API_URL, json=payload, stream=True, timeout=(30, 120))

        def stream_response():
            # Use iter_content to stream dynamically instead of waiting for newline breaks
            for chunk in response.iter_content(chunk_size=None, decode_unicode=True):
                if chunk:
                    yield chunk

        status.update(label="Streaming response...")
        full_response = st.write_stream(stream_response())
        status.update(label="Done!", state="complete", expanded=False)

    # Append bot response to session state
    st.session_state.messages.append({"role": "assistant", "content": full_response})
