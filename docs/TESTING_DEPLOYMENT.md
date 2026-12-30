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

## Load testing (Phase 12)
k6 or Artillery; ramp 100 → 100k connections where infra permits; measure p50/p99 latency, CPU, mem,
Redis throughput, DB performance; document measured capacity.

## Deployment (Phase 12)
- Next.js → Vercel.
- FastAPI gateway → long-running WS-capable host, multiple instances behind a WS-capable load balancer.
- Managed PostgreSQL; managed Redis with pub/sub.

_(commands + results filled in as phases complete)_
