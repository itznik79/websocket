# Master Plan

The 12-phase build plan for the realtime chat app. Build **strictly in order** — each phase leaves the
project runnable, tested, and documented before the next begins. Authoritative brief: `../CLAUDE.md`.

## Progress

| Phase | Title | Status |
| ----- | ----- | ------ |
| 1 | Project setup (scaffold) | ✅ done |
| 2 | DB & backend foundation | ✅ done |
| 3 | Auth & REST APIs | ✅ done (automated); manual real-token curl optional |
| 4 | WebSocket foundation | ✅ done |
| 5 | Core realtime messaging | ⬜ not started |
| 6 | Frontend integration | ⬜ not started |
| 7 | Redis & horizontal scaling | ⬜ not started |
| 8 | Reliability & recovery | ⬜ not started |
| 9 | Chat features | ⬜ not started |
| 10 | Observability & failure handling | ⬜ not started |
| 11 | Advanced queues (if justified) | ⬜ not started |
| 12 | Load testing & deployment | ⬜ not started |

## Phase details

### Phase 1 — Project setup
Scaffold the pnpm + uv monorepo; configure FastAPI and Next.js; Docker Compose with Postgres + Redis;
env vars + `.env.example`; dependencies, linting, base docs; verify both apps start. **No** DB models,
Socket.IO, Clerk, or chat UI yet.

**Done when:** `docker compose up` → pg + redis healthy; `GET /healthz` → `{"status":"ok"}`;
`uv run pytest` + `uv run ruff check` pass; `pnpm --filter web dev` serves the landing page.

### Phase 2 — DB & backend foundation
SQLAlchemy 2.0 async models (see `DATABASE_DESIGN.md`), async session management, Alembic migrations,
DB constraints + indexes, a `/healthz` that also checks the DB, verified CRUD.

### Phase 3 — Auth & REST APIs
Clerk token verification in FastAPI, user upsert/sync, channel + membership CRUD, DM create/open,
centralized authorization guards, tests for private-channel and DM access restrictions.

### Phase 4 — WebSocket foundation
Mount python-socketio on the FastAPI ASGI app, authenticated socket handshake (Clerk), room
join/leave, connection lifecycle, verified with a basic scripted client.

### Phase 5 — Core realtime messaging
Channel + DM message send, persistence in Postgres, `message:ack` + `clientMsgId` dedupe, history with
cursor pagination, multi-client realtime test.

### Phase 6 — Frontend integration
Clerk in Next.js, premium dark/glassy chat UI (channel/DM sidebar, message list, composer), reusable
`useSocket` hook, optimistic send + pending/sent states, connection status, REST history loading.

### Phase 7 — Redis & horizontal scaling
`AsyncRedisManager` for cross-instance broadcast, presence via connection-id sets + TTL,
recent-message cache, Redis-based rate limiting, verify messaging across ≥2 gateway instances.

### Phase 8 — Reliability & recovery
Transactional outbox (message + outbox event in one txn), outbox relay/worker, reconnect recovery via
last-seen cursors, graceful handling of gateway crashes and Redis interruptions, no silent loss.

### Phase 9 — Chat features
Typing indicators, multi-device presence (online iff ≥1 connection), read receipts, unread counts,
message edit/delete, user-specific notifications.

### Phase 10 — Observability & failure handling
Structured logging, OpenTelemetry, Prometheus metrics + Grafana, connection/throughput/latency/error/
outbox-lag metrics, graceful shutdown, health/readiness probes, failure drills.

### Phase 11 — Advanced queues (only if justified)
Evaluate RabbitMQ (reliable task distribution) and/or Kafka (high-throughput streaming). Integrate
only with a real use case; keep the system working throughout. Not both just to use both.

### Phase 12 — Load testing & deployment
k6/Artillery ramp from 100 → 100k connections where infra permits; measure p50/p99 latency, CPU, mem,
Redis + DB throughput; optimize bottlenecks; document measured capacity; deploy.
