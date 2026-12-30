# Realtime Chat

Production-scalable real-time chat (public/private channels + 1:1 DMs) built as a learning project.
Full brief, architecture, and phase plan live in [`CLAUDE.md`](./CLAUDE.md) and [`docs/`](./docs).

**Stack:** Next.js + Tailwind v4 + Clerk (frontend) · FastAPI + python-socketio + SQLAlchemy 2.0 async
(backend) · PostgreSQL · Redis.

## Prerequisites

- Node 22+, pnpm 9+
- Python 3.12+, [uv](https://docs.astral.sh/uv/)
- Docker + Docker Compose

## Quickstart (Phase 1)

```bash
# 1. Start infrastructure (Postgres + Redis)
docker compose up -d
docker compose ps            # both should be "healthy"

# 2. Backend (FastAPI)
cd apps/backend
cp .env.example .env
uv sync
uv run uvicorn app.main:app --reload --port 8000
curl http://localhost:8000/healthz     # -> {"status":"ok"}

# 3. Frontend (Next.js) — in another terminal, from repo root
pnpm install
cp apps/web/.env.example apps/web/.env.local
pnpm --filter web dev                  # http://localhost:3000
```

## Repo layout

| Path | What |
| --- | --- |
| `apps/web` | Next.js App Router frontend |
| `apps/backend` | FastAPI REST + Socket.IO gateway (Python, managed by `uv`) |
| `packages/shared` | Shared TS event-protocol types + Zod schemas |
| `docs/` | Per-concern learning + design docs |
| `docker-compose.yml` | Local Postgres + Redis |

See `docs/MASTER_PLAN.md` for the 12-phase build plan and current progress.
