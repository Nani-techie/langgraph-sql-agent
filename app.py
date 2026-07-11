"""
app.py
------
Simple Streamlit chat UI on top of the LangGraph SQL agent.
"""

import streamlit as st

from sql_agent import ask

st.set_page_config(page_title="Text-to-SQL Agent", page_icon="🗄️")
st.title("🗄️ Ask your database")
st.caption("Powered by LangGraph — ask questions in plain English about the store database.")

with st.expander("Example questions"):
    st.markdown(
        """
        - How many orders are pending?
        - Which city has the most customers?
        - What are the top 5 best-selling products by quantity?
        - What's the average order value per customer?
        - Show me all cancelled orders from customers who signed up this year
        """
    )

if "history" not in st.session_state:
    st.session_state.history = []

for entry in st.session_state.history:
    with st.chat_message("user"):
        st.write(entry["question"])
    with st.chat_message("assistant"):
        st.write(entry["answer"])
        with st.expander("Show SQL used"):
            st.code(entry["sql"], language="sql")
            if entry["retries"] > 0:
                st.caption(f"⚠️ Took {entry['retries']} self-correction retry(ies) to get a working query.")

question = st.chat_input("Ask a question about customers, products, or orders...")

if question:
    with st.chat_message("user"):
        st.write(question)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            result = ask(question)
        st.write(result["final_answer"])
        with st.expander("Show SQL used"):
            st.code(result["sql_query"] or "(no query generated)", language="sql")
            if result["retries"] > 0:
                st.caption(f"⚠️ Took {result['retries']} self-correction retry(ies) to get a working query.")

    st.session_state.history.append(
        {
            "question": question,
            "answer": result["final_answer"],
            "sql": result["sql_query"],
            "retries": result["retries"],
        }
    )
