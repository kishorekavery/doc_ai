import streamlit as st
import asyncio
import requests
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.db.postgres import get_postgres_connection
from src.config.settings import TABLE_NAME, SCHEMA
from src.services.chat.utils import s3client


# Configure Streamlit page
st.set_page_config(page_title="Chatbot", layout="centered")
st.title("💬 MaintWiz AI Assistant")

async def get_available_pdfs(db_name):
    conn = await get_postgres_connection(db_name)
    query = f"SELECT distinct(doc_name) from {SCHEMA}.{TABLE_NAME}"
    rows = await conn.fetch(query)
    await conn.close()
    return [row['doc_name'] for row in rows]

# Sidebar for selecting PDFs
st.sidebar.title("📄 Select PDFs to Use")
doc_list = asyncio.run(get_available_pdfs("apollo"))
selected_pdfs = st.sidebar.multiselect("Choose documents", doc_list)

tag = st.sidebar.multiselect("Choose method",["document","troubleshooting"])

print(tag)
# Initialize session state for chat messages
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display previous messages
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# User input handling
user_input = st.chat_input("Type your message...")

thread_id = "user_1"

if user_input:
    # Append user message to session state
    st.session_state.messages.append({"role": "user", "content": user_input})

    # Display user message
    with st.chat_message("user"):
        st.markdown(user_input)

    # Prepare API request payload
    API_URL = "http://localhost:8001/query"
    payload = {
        "user_input": user_input,
        "doc_names": selected_pdfs,
        "thread_id": thread_id,
        "database_name": "apollo",
        "tag":tag[0] if tag else "document"
    }

    # Stream API response
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            response = requests.post(API_URL, json=payload, stream=True)
            full_response = ""
            message_placeholder = st.empty()

            for word in response.iter_lines():
                decoded_word = word.decode("utf-8")
                full_response += decoded_word + "\n"
                message_placeholder.markdown(full_response)

    # Append bot response to session state
    st.session_state.messages.append({"role": "assistant", "content": full_response})