# Text-to-SQL Agent (LangGraph + Ollama)

Ask questions about a database in plain English and get back a natural-language
answer, powered by a self-correcting agent built with LangGraph, running
entirely locally with Ollama (no API costs, fully offline-capable).

## Why this project

Built as a placement/resume project touching both SDE and AI/ML fundamentals:
- SDE: SQL, database schema design, API/UI wiring, input validation, error handling
- AI/ML: LLM prompting, agent orchestration, self-correction loops, evaluation

## Architecture

START -> check_relevance -> (irrelevant) -> respond_irrelevant -> END
check_relevance -> (relevant) -> generate_sql -> validate_sql
validate_sql -> (invalid, retries < 3) -> back to generate_sql
validate_sql -> (valid) -> execute_sql
execute_sql -> (db error, retries < 3) -> back to generate_sql
execute_sql -> (success) -> generate_response -> END

Guardrails included:
- Only SELECT statements are allowed (never INSERT/UPDATE/DELETE/DROP/ALTER)
- Queries are validated with EXPLAIN before being executed
- A relevance check filters out off-topic questions before hitting the LLM twice

## Setup

Install dependencies:
  pip install -r requirements.txt

Install Ollama and pull the model (free, runs locally):
  brew install ollama
  brew services start ollama
  ollama pull llama3.1

Generate the sample database:
  python setup_db.py

Try it from the command line:
  python sql_agent.py "How many orders are pending?"

Or launch the chat UI:
  streamlit run app.py

## Results

Ran 7 test questions against the sample database (customers, products, orders):
100% pass rate. See evaluate.py.

Known limitation: the relevance-check step (filtering off-topic questions)
is less reliable with a small local model (Llama 3.1 8B) than it would be with
a larger hosted model like GPT-4. This is a real, documented trade-off between
running fully local/free vs. a paid hosted API, worth discussing in interviews.

## Ideas to extend

- Add RAG with few-shot SQL examples for better query generation
- Try a larger local model or a hosted API and compare accuracy
- Add human-in-the-loop approval before executing queries
- Swap SQLite for Postgres and containerize with Docker

## Project structure

- setup_db.py - generates the sample SQLite database
- sql_agent.py - the LangGraph agent (core logic)
- app.py - Streamlit chat UI
- evaluate.py - test set + accuracy scoring
- requirements.txt
- .env.example
- README.md
