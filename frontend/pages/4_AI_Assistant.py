"""AI assistant: questions answered from the application's computed results."""

from __future__ import annotations

import streamlit as st
from components import api_client as api
from components.sidebar import data_banner, select_product, select_store
from components.style import note, setup_page

setup_page("AI Assistant", "Ask about sales, forecasts, accuracy and products to monitor")
health = data_banner()
store = select_store(key="ai_store")
product = select_product(store, allow_all=True, key="ai_product")
st.sidebar.caption("The selected store and product are used when your question does not name them.")

if health["llm_enabled"]:
    note("An LLM is configured: it may rephrase answers, but every number comes from the application's calculations.")
else:
    st.caption("Deterministic mode: answers are written from templates and the application's own calculations.")

SUGGESTIONS = ["Which store has the highest demand?", "Which products should we monitor?",
               "Which products have increasing or declining demand?", "How accurate was the last forecast?",
               "Explain the forecast for this product in simple terms."]

if "messages" not in st.session_state:
    st.session_state.messages = []

cols = st.columns(len(SUGGESTIONS))
clicked = next((q for col, q in zip(cols, SUGGESTIONS, strict=True) if col.button(q, key=f"s_{q}")), None)

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("tools"):
            with st.expander("Data used"):
                st.write(", ".join(t["tool"] for t in message["tools"]))
                st.json(message["tools"])

question = st.chat_input("Ask a question about your sales and forecasts") or clicked
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("Computing..."):
                reply = api.post("/agent/chat", api.query(message=question, store_id=store, product_id=product))
            st.markdown(reply["answer"])
            st.session_state.messages.append({"role": "assistant", "content": reply["answer"], "tools": reply["tools_used"]})
            if reply["tools_used"]:
                with st.expander("Data used"):
                    st.write(", ".join(t["tool"] for t in reply["tools_used"]))
                    st.json(reply["tools_used"])
        except api.ApiError as exc:
            st.error(str(exc))
