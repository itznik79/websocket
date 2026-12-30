# System Design

> Populated starting Phase 7 (scaling) and Phase 8 (delivery guarantees).

Planned topics: stateless gateway instances + horizontal scaling, WS-capable load balancing & sticky
sessions, Socket.IO Redis manager cross-instance fan-out, presence with connection-id sets + TTL,
recent-message caching, rate limiting, delivery guarantees (at-least-once + dedupe → effectively
exactly-once), and the path to measured 100k+ capacity.

Key questions this doc must answer:
- How does a message reach a user connected to a different gateway instance?
- How are duplicate messages prevented end-to-end?
- How is presence correct across multiple devices?
- How do we know (measure) the per-instance connection ceiling?

_(empty until Phase 7)_
