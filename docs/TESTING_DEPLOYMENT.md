# Testing & Deployment

> Grown every phase (tests) and finalized in Phase 12 (load testing + deploy).

## Testing strategy
Each phase ships appropriate tests. Essential end-to-end scenarios (built up over phases):
1. Two users authenticate and join the same channel.
2. Both receive messages in real time.
3. Private channel access is restricted.
4. Two users exchange private DMs.
5. Refreshing preserves message history.
6. Multiple tabs maintain correct presence.
7. Multiple gateway instances exchange messages through Redis.
8. Duplicate submissions do not create duplicate records.
9. Gateway disconnect triggers reconnection + message recovery.
10. Redis interruption does not silently lose persisted messages.
11. Postgres failure produces an honest send failure.
12. Rate limiting rejects excessive requests.

## Manual real-token check (Phase 3 — Clerk auth end-to-end)

Automated tests override auth. To verify a *real* Clerk token all the way through the backend:

1. Start infra + backend + web:
   ```bash
   docker compose up -d
   (cd apps/backend && uv run uvicorn app.main:app --reload --port 8000)
   pnpm --filter web dev
   ```
2. In the browser, sign in at http://localhost:3000, then open DevTools → Console and run:
   ```js
   await window.Clerk.session.getToken()
   ```
   Copy the printed JWT (it's short-lived — use it within ~60s).
3. Call the backend with it:
   ```bash
   TOKEN="<paste jwt>"
   curl -s -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/me
   # -> {"id":"...","username":"...","avatar_url":"..."}  (your users row, lazily created)

   curl -s -X POST http://localhost:8000/api/channels \
     -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
     -d '{"slug":"deploys","name":"Deploys","is_private":false}'
   ```
Expected: `/api/me` returns your profile (and a `users` row now exists in Postgres); creating a
channel returns 201.

## Load testing (Phase 12)
k6 or Artillery; ramp 100 → 100k connections where infra permits; measure p50/p99 latency, CPU, mem,
Redis throughput, DB performance; document measured capacity.

## Deployment (Phase 12)
- Next.js → Vercel.
- FastAPI gateway → long-running WS-capable host, multiple instances behind a WS-capable load balancer.
- Managed PostgreSQL; managed Redis with pub/sub.

_(commands + results filled in as phases complete)_
