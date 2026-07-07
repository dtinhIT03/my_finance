# Personal Finance App

FastAPI monolith for tracking a single user's monthly budget, transactions, food spending, savings funds, and reminders.

## Local development

1. Copy `.env.example` to `.env`.
2. Run `uv sync`.
3. Run `uv run alembic upgrade head`.
4. Run `uv run uvicorn app.main:app --reload`.

## Test

- `uv run pytest`

## Docker

- `docker compose up --build`
