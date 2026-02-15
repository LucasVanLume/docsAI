import streamlit as st
import requests
import json
import os

# Configuration
API_URL = os.getenv("API_URL", "http://localhost:8000/api/v1")

st.set_page_config(page_title="DocsAI - Agile RAG", layout="wide")

st.title("DocsAI - Agile RAG")
st.markdown("Query your Agile User Stories with timeline awareness.")

# Sidebar for Ingestion
with st.sidebar:
    st.header("Ingestion")
    dir_path = st.text_input("Directory Path to Ingest", value="./data")
    if st.button("Ingest"):
        with st.spinner("Ingesting..."):
            try:
                response = requests.post(f"{API_URL}/ingest", json={"directory_path": dir_path})
                if response.status_code == 200:
                    st.success(response.json()["message"])
                else:
                    st.error(f"Error: {response.text}")
            except Exception as e:
                st.error(f"Connection Error: {e}")

# Chat Interface
st.header("Chat")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Ask about User Stories..."):
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Get response
    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        try:
            response = requests.post(f"{API_URL}/chat", json={"question": prompt})
            if response.status_code == 200:
                data = response.json()
                answer = data.get("answer", "")
                sources = data.get("sources", [])
                
                # Format sources
                source_text = "\n\n**Sources:**"
                for source in sources:
                    source_text += f"\n- Sprint {source['sprint']}: `{source['file']}`"
                
                full_response = answer + source_text
                message_placeholder.markdown(full_response)
                st.session_state.messages.append({"role": "assistant", "content": full_response})
            else:
                st.error(f"API Error: {response.text}")
        except Exception as e:
            st.error(f"Connection Error: {e}")
