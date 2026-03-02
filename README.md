# IBKR Daily Agent (MVP)

This repository scaffolds a minimal vertical slice for the IBKR Daily Agent. Services use Python 3.11, Poetry, FastAPI, Postgres, and Redis.

## Quick start
- `make bootstrap` – install tooling/deps (stub for now).
- `make up` – start Postgres/Redis and services with Docker Compose.
- `make down` – stop all Docker Compose services.
- `make test` – run unit tests.
- `make lint` / `make fmt` – lint and format code.

Compose uses `docker-compose-data.yml` for persisted Postgres/Redis volumes. Combine with `docker-compose.yml` when bringing the stack up.

## Env and migrations
- Copy `.env.example` to `.env` and set credentials/keys.
- Run migrations via `python -m apps.console.migrate_db` (uses settings from `.env`).
- Logs are structured JSON to stdout; artifacts and reports live under `out/`.
