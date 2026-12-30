# Reliability

> Populated starting Phase 8, expanded in Phase 10.

Planned topics: the transactional outbox (persist message + event in one txn), the outbox relay/worker,
reconnect recovery via last-seen cursors, idempotency & dedupe, backpressure, and failure behavior:
- **Redis down** — no cross-instance fan-out; single-instance delivery continues, writes still persist,
  reconnect with backoff; nothing lost.
- **Gateway crash** — clients reconnect via the LB to another instance and replay missed messages;
  unpublished outbox rows relayed by survivors.
- **Postgres blip** — writes fail fast, client shows "not sent / retry"; never a false ack.
- **Graceful shutdown** — stop accepting, drain, flush outbox on SIGTERM.

Failure drills (to run and document): kill Redis, kill a gateway, pause Postgres.

_(empty until Phase 8)_
