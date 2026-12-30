# Architecture

How the system is put together and why. Authoritative brief: `../CLAUDE.md`.

## Topology

```
                   ┌─────────────────────────────────────────────┐
  Browser ─(WSS)──>│ WS Load Balancer ─> N × FastAPI/Socket.IO     │──> Redis
                   │                      gateway instances        │    (pub/sub, presence,
                   └─────────────────────────────────────────────┘     cache, rate limit)
                                              │
  Browser ─(HTTPS)─> Next.js ─> FastAPI REST ─┴──────────────────────> PostgreSQL (durable truth)
                      (Vercel)   (long-running host)
```

- **Frontend (`apps/web`)** — Next.js App Router, renders the UI and calls REST APIs for history and
  CRUD. Connects to the gateway over a WebSocket for realtime. Deployable to Vercel.
- **Backend (`apps/backend`)** — one FastAPI application exposing both the REST API and the
  python-socketio ASGI gateway. **Long-running** (not serverless), so it can hold tens of thousands of
  persistent WebSocket connections per instance.
- **Shared (`packages/shared`)** — TypeScript event-protocol types + Zod schemas, so client and server
  agree on message shapes.
- **PostgreSQL** — the durable source of truth (users, channels, DMs, messages, receipts, outbox).
- **Redis** — the shared realtime plane: Socket.IO cross-instance pub/sub, presence, recent-message
  cache, rate limiting.

## Why this split

**Why a long-running Python service and not serverless functions?**
Holding 100k+ persistent WebSocket connections requires processes that stay up and keep connection
state in memory. Serverless functions are optimized for short request/response work and are
cost/connection-prohibitive for huge numbers of always-open sockets. So the gateway runs as a
long-running service we scale horizontally; only the stateless Next.js frontend is a good fit for
Vercel.

**Why Redis between gateway instances?**
With many gateway instances, two chatting users may be connected to *different* instances. Socket.IO's
Redis manager publishes every room broadcast to Redis; all instances subscribe and re-emit to their
local sockets. This is what makes horizontal scaling work — any instance can reach any user.

**Why Postgres as source of truth, Redis as a cache?**
Messages must survive restarts and be queryable with history/pagination — that's Postgres. Redis holds
ephemeral/hot state (presence, recent messages, rate-limit counters) where speed matters and loss is
tolerable.

**How scaling works (the "lakhs" story).**
Gateway instances are stateless (shared state lives in Redis/Postgres), so capacity grows by adding
instances behind a WS-capable load balancer. The real per-instance connection ceiling is **measured**
in Phase 12, not assumed; `N = target ÷ measured-per-instance`.

## Request/data flows

- **Send a message:** client generates `clientMsgId` → optimistic render → `message:send` to gateway →
  validate + authorize → **persist to Postgres (before ack)** → `message:ack` with canonical id →
  broadcast `message:new` to the room (via Redis across instances) → recipients' clients dedupe by
  `clientMsgId`.
- **Load history:** client → Next.js → FastAPI REST → Postgres (cursor pagination), hot recent served
  from the Redis cache.
- **Auth:** Clerk issues a session token; it is verified on both REST calls and the socket handshake;
  the Clerk user is upserted into the `User` table.

## Technology rationale (summary)

| Choice | Why |
| --- | --- |
| FastAPI + python-socketio | Async ASGI, first-class WebSocket + Socket.IO, long-running service |
| SQLAlchemy 2.0 async + asyncpg | Modern typed async ORM over Postgres |
| Alembic | Versioned, reviewable schema migrations |
| Pydantic v2 | Validate every inbound event + config, no trust in client input |
| Redis | Socket.IO fan-out, presence, cache, rate limiting in one dependency |
| Next.js + Tailwind v4 | App Router SSR + fast, custom premium UI |
| Clerk | Managed auth without rolling our own sessions |
| uv / pnpm | Fast, reproducible dependency management per ecosystem |

Detailed scaling, delivery guarantees, and failure behavior live in `SYSTEM_DESIGN.md` and
`RELIABILITY.md` as those phases are built.
