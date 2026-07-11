"""
sql_agent.py
------------
A Text-to-SQL agent built with LangGraph, with a self-correction retry loop.
"""

import os
import re
import sqlite3
from typing import TypedDict

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_ollama import ChatOllama
from langgraph.graph import END, START, StateGraph

load_dotenv()

DB_PATH = "store.db"
MAX_RETRIES = 3

llm = ChatOllama(
    model=os.getenv("OLLAMA_MODEL", "llama3.1"),
    temperature=0,
)

FORBIDDEN_KEYWORDS = ["insert", "update", "delete", "drop", "alter", "truncate", "attach"]


class AgentState(TypedDict):
    question: str
    is_relevant: bool
    sql_query: str
    validation_error: str
    query_result: str
    retries: int
    final_answer: str


def get_schema():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT sql FROM sqlite_master WHERE type='table'")
    schema = "\n\n".join(row[0] for row in cur.fetchall() if row[0])
    conn.close()
    return schema


def extract_sql(text):
    match = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def check_relevance(state):
    schema = get_schema()
    prompt = f"""You are a router. Given this database schema:

{schema}

And this user question: "{state['question']}"

Reply with exactly one word: "relevant" if this question could be answered
by querying this database, or "irrelevant" if it has nothing to do with
this database (e.g. general chit-chat, weather, unrelated topics)."""

    response = llm.invoke([HumanMessage(content=prompt)])
    verdict = response.content.strip().lower()
    return {**state, "is_relevant": "relevant" in verdict}


def respond_irrelevant(state):
    return {
        **state,
        "final_answer": (
            "That question doesn't seem related to this database "
            "(customers, products, orders). Try asking something like "
            "'How many orders were placed last month?'"
        ),
    }


def generate_sql(state):
    schema = get_schema()
    error_context = ""
    if state.get("validation_error"):
        error_context = f"""
Your previous attempt failed with this error:
{state['validation_error']}

Previous query was:
{state.get('sql_query', '')}

Fix the query so it works correctly."""

    prompt = f"""You are a SQLite expert. Given this schema:

{schema}
{error_context}

Write a single read-only SQL SELECT query that answers this question:
"{state['question']}"

Rules:
- Only use SELECT statements. Never INSERT, UPDATE, DELETE, DROP, or ALTER.
- Return ONLY the SQL query, no explanation, no markdown fences.
- Use table/column names exactly as they appear in the schema above."""

    response = llm.invoke([HumanMessage(content=prompt)])
    sql_query = extract_sql(response.content)
    return {**state, "sql_query": sql_query, "validation_error": ""}


def validate_sql(state):
    query = state["sql_query"].strip().lower()

    if not query.startswith("select"):
        return {**state, "validation_error": "Query must start with SELECT (read-only queries only)."}

    for keyword in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{keyword}\b", query):
            return {**state, "validation_error": f"Query contains forbidden keyword: {keyword}"}

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute(f"EXPLAIN {state['sql_query']}")
        conn.close()
    except sqlite3.Error as e:
        return {**state, "validation_error": f"SQL syntax error: {e}"}

    return {**state, "validation_error": ""}


def execute_sql(state):
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(state["sql_query"])
        columns = [desc[0] for desc in cur.description] if cur.description else []
        rows = cur.fetchall()
        conn.close()

        if not rows:
            result = "Query ran successfully but returned no rows."
        else:
            header = " | ".join(columns)
            body = "\n".join(" | ".join(str(v) for v in row) for row in rows[:20])
            result = f"{header}\n{body}"
            if len(rows) > 20:
                result += f"\n... ({len(rows) - 20} more rows truncated)"

        return {**state, "query_result": result, "validation_error": ""}
    except sqlite3.Error as e:
        return {**state, "validation_error": f"Execution error: {e}"}


def generate_response(state):
    prompt = f"""The user asked: "{state['question']}"

The SQL query executed was:
{state['sql_query']}

The raw result was:
{state['query_result']}

Write a short, clear, natural-language answer to the user's question based
on this result. Don't mention SQL or the query itself, just answer plainly."""

    response = llm.invoke([HumanMessage(content=prompt)])
    return {**state, "final_answer": response.content.strip()}


def increment_retries(state):
    return {**state, "retries": state.get("retries", 0) + 1}


def route_after_relevance(state):
    return "generate_sql" if state["is_relevant"] else "respond_irrelevant"


def route_after_validation(state):
    if state["validation_error"]:
        if state.get("retries", 0) >= MAX_RETRIES:
            return "give_up"
        return "retry"
    return "execute_sql"


def route_after_execution(state):
    if state["validation_error"]:
        if state.get("retries", 0) >= MAX_RETRIES:
            return "give_up"
        return "retry"
    return "generate_response"


def give_up(state):
    return {
        **state,
        "final_answer": (
            "I wasn't able to generate a working query after several attempts. "
            f"Last error: {state.get('validation_error', 'unknown error')}"
        ),
    }


def build_graph():
    workflow = StateGraph(AgentState)

    workflow.add_node("check_relevance", check_relevance)
    workflow.add_node("respond_irrelevant", respond_irrelevant)
    workflow.add_node("generate_sql", generate_sql)
    workflow.add_node("validate_sql", validate_sql)
    workflow.add_node("execute_sql", execute_sql)
    workflow.add_node("generate_response", generate_response)
    workflow.add_node("increment_retries", increment_retries)
    workflow.add_node("give_up", give_up)

    workflow.add_edge(START, "check_relevance")
    workflow.add_conditional_edges(
        "check_relevance",
        route_after_relevance,
        {"generate_sql": "generate_sql", "respond_irrelevant": "respond_irrelevant"},
    )
    workflow.add_edge("respond_irrelevant", END)

    workflow.add_edge("generate_sql", "validate_sql")
    workflow.add_conditional_edges(
        "validate_sql",
        route_after_validation,
        {"execute_sql": "execute_sql", "retry": "increment_retries", "give_up": "give_up"},
    )

    workflow.add_conditional_edges(
        "execute_sql",
        route_after_execution,
        {"generate_response": "generate_response", "retry": "increment_retries", "give_up": "give_up"},
    )

    workflow.add_edge("increment_retries", "generate_sql")
    workflow.add_edge("generate_response", END)
    workflow.add_edge("give_up", END)

    return workflow.compile()


def ask(question):
    graph = build_graph()
    initial_state = {
        "question": question,
        "is_relevant": False,
        "sql_query": "",
        "validation_error": "",
        "query_result": "",
        "retries": 0,
        "final_answer": "",
    }
    return graph.invoke(initial_state)


if __name__ == "__main__":
    import sys

    q = " ".join(sys.argv[1:]) or "How many orders are pending?"
    print(f"Question: {q}\n")
    result = ask(q)
    print("SQL used:", result["sql_query"])
    print("\nAnswer:", result["final_answer"])
