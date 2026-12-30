# Backend Learning Notes

> Populated starting Phase 1 (config/logging), expanded through Phases 2–5, 8, 10.

Planned topics: FastAPI app factory + ASGI, dependency injection, Pydantic v2 settings & validation,
SQLAlchemy 2.0 async sessions & unit-of-work, Alembic migrations, structured logging, error handling,
rate limiting, the transactional outbox pattern, and graceful shutdown.

---

## Phase 1 — FastAPI skeleton (app factory, config, logging, health)

**What we implemented.** `apps/backend/app/main.py` with a `create_app()` **application factory**, a
`GET /healthz` endpoint, CORS middleware, and a `lifespan` context manager. Config lives in
`app/config.py` (`pydantic-settings`), logging in `app/logging.py`, with a smoke test in
`tests/test_health.py`. Deps + lint via `uv` and `ruff` (`pyproject.toml`).

**Why.**
- *App factory* (`create_app()` instead of a module-level `app` with everything attached) keeps
  construction explicit and testable — tests build a fresh app without side effects, and later phases
  wire the DB/Redis/Socket.IO through the same function.
- *pydantic-settings* validates and types every config value from the environment, so no secrets or
  URLs are hardcoded and bad config fails fast at startup.
- *lifespan* is the modern FastAPI startup/shutdown hook; Phase 2 opens/closes the DB + Redis pools
  here (and Phase 10 adds graceful shutdown).

**How it works internally.** `uvicorn app.main:app` imports the module, which calls `create_app()`
once to build the ASGI app. `get_settings()` is `@lru_cache`d so settings are parsed a single time per
process. `TestClient(create_app())` drives the app in-process for tests.

**Key concepts.** ASGI, application factory, dependency/config injection, ASGI lifespan, CORS,
liveness probe.

**Decisions / alternatives.** App factory over a bare global app (testability). `uv` over
pip+venv/Poetry (speed, reproducible lockfile). Stdlib logging now, `structlog` + OpenTelemetry
deferred to Phase 10 (avoid premature complexity).

**Run / test.**
```bash
cd apps/backend && cp .env.example .env && uv sync
uv run uvicorn app.main:app --reload --port 8000   # curl :8000/healthz -> {"status":"ok"}
uv run pytest -q         # health test
uv run ruff check .      # lint
```

**Common issues.** Default Postgres/Redis ports (5432/6379) were already taken locally, so Compose
remaps to host **5544/6399**; the backend connects via those (`.env`). `TestClient` emits a Starlette
deprecation warning about `httpx` — harmless for now.

**Interview questions.** Why an app factory? What does ASGI lifespan replace (`@app.on_event`)? How
does pydantic-settings prevent config drift and secret leakage? Liveness vs readiness probes?

---

## Phase 2 — DB foundation (async SQLAlchemy, models, Alembic, readiness)

**What we implemented.** `app/db.py` (declarative `Base`, lazy async engine + `async_sessionmaker`,
`get_session` request dependency, `check_db`, `dispose_engine`), `app/models.py` (8 ORM models with
DB-level constraints), Alembic async migrations (`alembic/`), a `/readyz` probe that pings the DB,
and DB tests in `tests/` (real Postgres, transaction-rollback isolation).

**Why.**
- *Async engine + sessionmaker* match FastAPI's async stack; `asyncpg` is the fast native driver.
  `pool_pre_ping=True` transparently drops dead connections (survives DB restarts).
- *Lazy singletons* (`get_engine`/`get_sessionmaker`) create one pool per process, built on first use
  — so importing the module (e.g. in Alembic) doesn't open connections.
- *`get_session` dependency* gives each request its own session with guaranteed cleanup (unit of work).
- *Constraints in the schema* (not just app code): `num_nonnulls(channel_id, conversation_id)=1`,
  `UNIQUE(author_id, client_msg_id)`, body-length + receipt-state CHECKs. The DB is the last line of
  defense — correctness shouldn't depend on every code path remembering to validate.
- *Liveness vs readiness*: `/healthz` = "process up"; `/readyz` = "can reach the DB" (503 if not).
  Orchestrators use readiness to decide whether to send traffic.

**How it works internally.** `Base.metadata` collects every model's table. Alembic's `env.py` imports
`app.models` (registering them) and sets `target_metadata = Base.metadata`, so
`alembic revision --autogenerate` diffs the models against the live DB and emits the migration. The
DB URL comes from our pydantic `Settings` (via `config.set_main_option`), never hardcoded in
`alembic.ini`. `BigInteger` PKs become Postgres identity/BIGSERIAL.

**Key concepts.** Async engine/connection pool, session/unit-of-work, declarative mapping
(`Mapped[...]`/`mapped_column`), migrations vs `create_all`, autogenerate, CHECK/UNIQUE/partial
indexes, composite PKs, FK `ON DELETE CASCADE`, soft delete, keyset-pagination indexes.

**Decisions / alternatives.** Alembic migrations over `metadata.create_all()` (versioned, reviewable,
production-safe). BIGINT message id over UUID (ordering/replay). Tests against real Postgres over
SQLite (SQLite lacks `num_nonnulls`, JSONB, and the exact CHECK semantics) — isolated via per-test
transaction rollback and a fresh engine per test (keeps asyncpg bound to that test's event loop).

**Run / test.**
```bash
docker compose up -d                                   # Postgres must be running
cd apps/backend
uv run alembic upgrade head                            # apply migrations
uv run alembic revision --autogenerate -m "msg"        # after editing models
uv run pytest -q                                        # 4 tests (health + 3 DB)
curl localhost:8010/readyz                              # {"status":"ok","db":"up"}
```

**Common issues.** Ports: 8000/8001 were occupied by other local services/Docker during dev — use
`:8010`+ for ad-hoc backend runs (the default stays `:8000`). Alembic autogenerate needs the DB up.
Ruff excludes the generated `alembic/` dir. Async test fixtures: set
`asyncio_default_fixture_loop_scope = "function"` to silence pytest-asyncio's warning.

**Interview questions.** Migrations vs `create_all` — why does production need migrations? What does
`pool_pre_ping` solve? Why enforce invariants with DB constraints instead of app code? Why a BIGINT
id for ordered messages? How do you isolate DB tests without polluting data?
