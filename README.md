# HR Policy and Leave Assistant

Field Ready Week 4 capstone (FDE program).

A self-service assistant that answers HR policy questions with citations,
never exposes manager-only documents, and routes leave requests through
manager approval.

## Project layout

- `app/` - FastAPI service, agent, RAG, mock HR API, database code
- `data/policies/` - synthetic policy documents
- `data/seed/` - seed data (employees.json)
- `sql/` - database schema
- `scripts/` - seed and ingest scripts
- `tests/` - pytest tests
- `eval/` - golden set and results
- `n8n/` - exported workflow
- `docs/` - architecture diagram and AI-use log

## Setup (work in progress)

    python3 -m venv .venv
    source .venv/bin/activate
    cp .env.example .env
    python scripts/make_seed.py
