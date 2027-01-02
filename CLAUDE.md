# CLAUDE.md — Production-scalable real-time chat (persistent project brief)

> This file is the single source of truth for the project. It is loaded every session so context is
> never lost. Keep the **"Current status"** section updated at the end of each phase.

---

## Current status

- **Active phase:** Phase 4 ✅ complete & browser-verified. Next: Phase 5 (core realtime messaging).
- **Completed phases:**
  - P1 — monorepo scaffold, FastAPI `/healthz`, Next.js dark landing page, Docker Compose, docs.
  - P2 — SQLAlchemy 2.0 async models (8 tables, finalized schema w/ `pair_key`), `app/db.py`
    (engine/session/Base), Alembic initial migration applied, `/readyz` DB probe, 4 tests pass
    (health + round-trip + single-target CHECK + idempotency UNIQUE), ruff clean.
- **Local ports (remapped to avoid clashes):** Postgres `localhost:5544`, Redis `localhost:6399`,
  backend default `:8000` (8000/8001 were busy during dev — use `:8010`+ for ad-hoc runs),
  web `:3000`. Infra left running via `docker compose`.
- **DB workflow:** edit `app/models.py` → `uv run alembic revision --autogenerate -m "..."` →
  review → `uv run alembic upgrade head`. Tests need Postgres up (they hit the real DB, rollback).
- **Clerk FE (pulled forward from P6):** ✅ built & verified running. `@clerk/nextjs` v7 —
  `proxy.ts` (protects `/chat`, uses `req.nextUrl.pathname` not the deprecated `createRouteMatcher`),
  `<ClerkProvider>` in layout (inside `<body>`), server `Header` with `<UserButton>`, hosted
  `/sign-in` + `/sign-up`, protected `/chat` placeholder. Verified: `/`→200, `/sign-in`→200 (SignIn
  renders), `/chat`→307 redirect to sign-in. `tsc` clean.
- **ENV = SINGLE ROOT `.env`** (user decision). Both apps read ONE file at repo root; NO per-app
  `.env`. Backend: `app/config.py` `_ROOT_ENV = parents[3]/.env`. Frontend: `next.config.ts` loads it
  via `dotenv` (NEXT_PUBLIC_* get inlined; secrets stay server-side). Template: root `.env.example`.
  Clerk app = `shining-sunbeam-3960`; issuer `https://shining-sunbeam-3960.clerk.accounts.dev`
  (`CLERK_ISSUER` in `.env`, for backend token verify).
- **P3 backend auth ✅:** `app/auth.py` (JWKS verify + lazy user upsert + `get_current_user`),
  `app/authz.py` (member/participant guards + DM get-or-create via `pair_key`), `app/schemas.py`,
  `app/routers/{me,channels,conversations}.py` wired at `/api`. Slug user-provided (409 on dup).
  9 tests pass (4 DB + 5 API, auth overridden + savepoint rollback), ruff clean. Live-checked:
  missing/garbage token → 401. Manual real-token curl recipe in `docs/TESTING_DEPLOYMENT.md`.
  Webhook user-sync deferred until backend is deployed (needs public URL).
- **P4 WebSocket foundation ✅:** `app/socket.py` (AsyncServer, connect handshake w/ Clerk verify +
  upsert, disconnect, `channel:join/leave`, `dm:open`, `ping:test`), mounted as
  `socket_app = ASGIApp(sio, other_asgi_app=app)` → run `uvicorn app.main:socket_app`. WebSocket-only
  transport. 11 tests pass (4 DB + 5 API + 2 socket). Browser-verified with real token: connect +
  ping (`you: Nikhil`) + authorized join + forbidden join. No messaging/presence yet.
- **Next up (P5 — core realtime messaging):** `message:send` (validate → authz → **persist to
  Postgres before ack** → `message:ack` with canonical id → broadcast `message:new` to the room),
  `clientMsgId` dedupe, channel + DM history via REST cursor pagination. Single-node (Redis fan-out
  is P7).

> Update this block after every phase: move the finished phase to "Completed", bump "Active phase",
> note anything that deviated from the plan.

---

## 1. Objective

Build a premium-looking, production-*shaped* real-time chat app that I also deeply understand (this is
a learning project for SWE interviews). Features: public/private group channels, 1:1 DMs, realtime
messaging, typing indicators, online presence, message history, read receipts, unread counts, reliable
delivery, reconnect recovery. Architecture must scale toward **100k+ concurrent connections** via
horizontal scaling.

I must be able to explain *why it works*: how a message reaches a user on another gateway node, how
duplicates are prevented, what happens when Redis goes down, what happens when a gateway crashes, and
how capacity is *measured* (not assumed).

---

## 2. Technology stack (authoritative)

**Frontend:** Next.js (App Router) · TypeScript · Tailwind CSS v4 · socket.io-client · Clerk auth.

**Backend:** Python 3.12+ · FastAPI · python-socketio (ASGI) · Uvicorn · SQLAlchemy 2.0 (async) ·
Pydantic v2 · Alembic. Runs as a **long-running service**, never a serverless WebSocket function.
Backend deps managed with **`uv`**.

**Infrastructure:** PostgreSQL (durable source of truth) · Redis (Socket.IO cross-instance pub/sub,
presence, recent-message cache, rate limiting) · Docker + Docker Compose · pnpm workspaces.

**Future (only when justified):** transactional outbox, background workers, RabbitMQ or Kafka,
OpenTelemetry + Prometheus + Grafana, k6/Artillery load testing.

**Local toolchain (verified):** Python 3.14, uv 0.11, Docker 29 + Compose v5, pnpm 9, Node 22.

---

## 3. Architecture

Clear separation between frontend and realtime backend.

```
Browser ─(WSS)──> WS Load Balancer ─> N × FastAPI/Socket.IO gateway instances ─> Redis (pub/sub, presence, cache)
Browser ─(HTTPS)─> Next.js ─────────> FastAPI REST API ───────────────────────> PostgreSQL (durable truth)
```

- `apps/web` — Next.js frontend + REST integration.
- `apps/backend` — FastAPI REST API **and** Socket.IO ASGI gateway (Python; outside the pnpm graph,
  managed by `uv`).
- `packages/shared` — shared TS event types + Zod validation schemas.
- PostgreSQL — durable source of truth. Redis — shared realtime infrastructure.
- Clerk tokens verified on **both** REST and Socket.IO connections.

Deployment target: Next.js → Vercel; FastAPI gateway → long-running WS-capable host (multiple
instances behind a WS-capable load balancer); managed Postgres; managed Redis with pub/sub.

---

## 4. Repo layout

```
websocket/
  CLAUDE.md                    # this file — persistent brief
  pnpm-workspace.yaml          # workspaces: apps/web, packages/shared
  package.json                 # root scripts
  docker-compose.yml           # postgres:16 + redis:7 (healthchecks, volumes)
  .env.example  .gitignore  README.md
  docs/  MASTER_PLAN.md ARCHITECTURE.md WEBSOCKET_LEARNING.md BACKEND_LEARNING.md
         FRONTEND_LEARNING.md DATABASE_DESIGN.md SYSTEM_DESIGN.md RELIABILITY.md TESTING_DEPLOYMENT.md
  apps/web/                    # Next.js App Router + TS + Tailwind v4
  apps/backend/                # FastAPI (uv): app/main.py, app/config.py, app/logging.py, tests/
  packages/shared/             # src/events.ts, src/index.ts
```

---

## 5. Data model (SQLAlchemy + Alembic) — built in Phase 2+

Models: **User**(id, clerkId, username, avatarUrl, createdAt) · **Channel**(id, slug, name, isPrivate,
createdAt) · **ChannelMember**(channelId, userId, role, joinedAt, lastReadMessageId/lastReadAt) ·
**Conversation**(id, canonical participant-pair key, createdAt) ·
**ConversationParticipant**(conversationId, userId, lastReadMessageId/lastReadAt) ·
**Message**(id, clientMsgId, body, authorId, channelId?, conversationId?, createdAt, editedAt?,
deletedAt?) · **MessageReceipt**(messageId, userId, state, timestamp) ·
**OutboxEvent**(id, type, payload, createdAt, publishedAt?).

Constraints: exactly one of `channelId`/`conversationId` set on a message (CHECK); unique
`(authorId, clientMsgId)` for idempotency; unique DM participant pair; composite keys + FKs with
cascade; indexes for channel/conversation cursor pagination; body-length limits. Persist in DB
transactions.

---

## 6. Realtime protocol

**Rooms:** `channel:{channelId}`, `dm:{conversationId}`, `user:{userId}`.

**Client → server:** `channel:join`, `channel:leave`, `dm:open`, `message:send`, `typing:start`,
`typing:stop`, `message:read`.

**Server → client:** `message:new`, `message:ack`, `typing`, `presence:update`, `error`.

**Delivery contract:** client generates `clientMsgId` → optimistic render → backend validates &
**persists before ack** → acks with canonical id → broadcasts to room → client **dedupes** by
`clientMsgId`. Never ack a message as sent before durable persistence. At-least-once + dedupe =
exactly-once as the user perceives it. Reconnect replays from last-seen cursor.

---

## 7. Phase roadmap (build strictly in order — never build ahead)

- **P1 — Project setup:** monorepo scaffold, FastAPI + Next.js configured, Docker Compose (Postgres +
  Redis), env vars + `.env.example`, deps/lint/docs, both apps start. ← CURRENT
- **P2 — DB & backend foundation:** SQLAlchemy async models, async sessions, Alembic migrations,
  constraints + indexes, `/healthz` DB check, CRUD verified.
- **P3 — Auth & REST:** Clerk token verification, user upsert, channel/membership + DM CRUD,
  centralized authorization guards, private-access tests.
- **P4 — WebSocket foundation:** python-socketio ASGI mount, authenticated handshake, room mgmt,
  connection lifecycle, basic-client test.
- **P5 — Core realtime messaging:** channel + DM send, Postgres persistence, acks + `clientMsgId`
  dedupe, history + cursor pagination, multi-client test.
- **P6 — Frontend integration:** Clerk in Next.js, premium dark/glassy UI (sidebar, message list,
  composer), `useSocket` hook, optimistic UI, connection status, REST history.
- **P7 — Redis & horizontal scaling:** `AsyncRedisManager`, cross-instance broadcast, presence
  (connection-id sets + TTL), recent-message cache, Redis rate limiting, multi-instance verify.
- **P8 — Reliability & recovery:** transactional outbox (message + event in one txn), outbox
  relay/worker, reconnect replay cursor, Redis/gateway failure handling, no silent loss.
- **P9 — Chat features:** typing, multi-device presence (online iff ≥1 connection), read receipts,
  unread counts, edit/delete, user notifications.
- **P10 — Observability & failure handling:** structured logs, OpenTelemetry, Prometheus/Grafana,
  graceful shutdown, readiness probes, failure drills (Redis/PG/gateway).
- **P11 — Advanced queues:** RabbitMQ and/or Kafka **only when justified** (not both for show).
- **P12 — Load testing & deploy:** k6/Artillery ramp 100 → 100k where infra permits; measure
  p50/p99, CPU, mem, Redis + DB throughput; document real capacity; deploy.

---

## 8. Security & reliability rules

Validate every incoming event (Pydantic / shared Zod schemas). Never trust client-supplied room IDs —
verify channel membership / DM participation server-side on every op. Rate-limit. Limit payload size.
Prevent duplicates. Handle reconnects + stale connections. Secrets only via env (never commit Clerk
secrets or DB creds). Degrade gracefully on Redis/Postgres outage. Never report a message as sent if
persistence failed.

---

## 9. How to work on this project (my rules — follow every phase)

1. Work **strictly phase by phase**; never implement future phases early.
2. Before each phase, **explain its objective, dependencies, and planned changes** first.
3. Leave the project **runnable** after every phase.
4. Production-quality, reusable code; no overengineering; small focused modules; clear separation.
5. Proper Python typing, async/await, Pydantic validation.
6. No hardcoded config/secrets.
7. **Run tests and verify** after each phase; update the relevant `docs/` file.
8. Never silently skip errors or mark incomplete work as done.
9. Maintain backward compatibility when changing existing functionality.
10. Ask for clarification only on real architectural/product decisions.
11. **Do not dump the whole app at once** — build progressively.
12. Keep the "Current status" block at the top of this file up to date.

---

## 10. Documentation map (`docs/`)

Per phase, each relevant doc records: what we implemented, why, how it works internally, key concepts,
architectural decisions + alternatives, run/test commands, common issues + fixes, and related
interview questions.

- `MASTER_PLAN.md` — the 12-phase plan + current progress.
- `ARCHITECTURE.md` — topology, components, data flow, stack rationale.
- `WEBSOCKET_LEARNING.md` · `BACKEND_LEARNING.md` · `FRONTEND_LEARNING.md` — concept notes.
- `DATABASE_DESIGN.md` — schema, constraints, indexes, migration notes.
- `SYSTEM_DESIGN.md` — scaling, Redis fan-out, presence, delivery guarantees.
- `RELIABILITY.md` — outbox, recovery, failure modes & drills.
- `TESTING_DEPLOYMENT.md` — test strategy, load testing, deploy steps.
