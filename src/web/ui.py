import streamlit as st
import asyncio
import requests
import sys, time
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
from src.db import get_postgres_connection
from src.config import TABLE_NAME, SCHEMA, API_URL
from src.services.chat import s3client


db_name = "apollo"
# Configure Streamlit page
st.set_page_config(page_title="Chatbot", layout="centered")
st.title("💬 MaintWiz AI Assistant")

async def get_available_pdfs(db_name):
    conn = await get_postgres_connection(db_name)
    if conn is None:
        return []
    try:
        query = f"SELECT distinct(doc_name) from {SCHEMA}.{TABLE_NAME}"
        rows = await conn.fetch(query)
        return [row['doc_name'] for row in rows]
    except Exception as e:
        print(f"Database error while fetching available PDFs (Tables might not be initialized yet): {e}")
        return []
    finally:
        await conn.close()

# Sidebar for selecting PDFs
st.sidebar.title("📄 Select PDFs to Use")
doc_list = asyncio.run(get_available_pdfs(db_name))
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
    payload = {
        "user_input": user_input,
        "doc_names": selected_pdfs,
        "thread_id": thread_id,
        "database_name": db_name,
        "tag":tag[0] if tag else "document"
    }

    # Stream API response using st.write_stream

        
    with st.chat_message("assistant"):
        status = st.status("Thinking...", state="running", expanded=True)
        
        status.update(label="Processing...")
        time.sleep(0.5)
        status.update(label="Updating...")
        time.sleep(0.5)
        status.update(label="Reading Context...")
        time.sleep(0.5)
        
        status.update(label="Generating Response...")
        response = requests.post(API_URL, json=payload, stream=True, timeout=(30, 120))  # connect=30s, read=120s
        
        def decode_lines():
            for line in response.iter_lines():
                if line:
                    decoded_word = line.decode("utf-8").strip()
                    yield decoded_word + "\n"
        
        status.update(label="Streaming response...")
        full_response = st.write_stream(decode_lines())
        status.update(label="Done!", state="complete", expanded=False)


    # Append bot response to session state
    st.session_state.messages.append({"role": "assistant", "content": full_response})


    # # Stream API response
    # with st.chat_message("assistant"):
    #     with st.spinner("Thinking..."):
    #         response = requests.post(API_URL, json=payload, stream=True)
    #         full_response = ""
    #         message_placeholder = st.empty()

    #         for word in response.iter_lines():
    #             decoded_word = word.decode("utf-8")
    #             full_response += decoded_word + "\n"
    #             message_placeholder.markdown(full_response)

    # # Append bot response to session state
    # st.session_state.messages.append({"role": "assistant", "content": full_response})