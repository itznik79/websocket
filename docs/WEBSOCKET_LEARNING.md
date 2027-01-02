# WebSocket Learning Notes

> Populated starting Phase 4. Each entry: what we implemented, why, how it works internally, key
> concepts/terminology, decisions + alternatives, run/test commands, common issues + fixes, and
> related interview questions.

Planned topics: HTTP upgrade handshake, WebSocket frames, Socket.IO vs raw WebSockets, the Engine.IO
transport layer, rooms & namespaces, heartbeats/ping-pong, reconnection + backoff, authenticating the
handshake, scaling with the Redis adapter/manager, and cross-instance broadcast.

---

## Phase 4 — WebSocket foundation (authenticated pipe + rooms)

**What we implemented.** `app/socket.py`: a `socketio.AsyncServer` (ASGI) with handlers for
`connect` (authenticated handshake), `disconnect`, `channel:join`/`channel:leave`, `dm:open`, and a
temporary `ping:test`. Mounted in `app/main.py` as `socket_app = ASGIApp(sio, other_asgi_app=app)`.
Tests in `tests/test_socket.py` (live uvicorn + real `socketio.AsyncClient`, Clerk mocked, real DB).

**Why / how it works.**
- *One process, two protocols.* `ASGIApp(sio, other_asgi_app=fastapi)` serves Socket.IO at
  `/socket.io/*` and lets FastAPI handle `/api/*`. FastAPI's lifespan still runs through the wrapper.
  Run it with `uvicorn app.main:socket_app`.
- *Auth once, at the handshake.* A socket is long-lived, so we verify the Clerk JWT in `connect`
  (reusing `verify_clerk_token` + `get_or_create_user` from Phase 3). Bad/missing token →
  `ConnectionRefusedError` rejects the connection. We stash `{user_id, username}` with
  `sio.save_session(sid, …)` and join the personal room `user:{id}`.
- *Rooms = membership of sockets.* `enter_room(sid, "channel:{id}")` / `"dm:{id}"`. Joining re-checks
  authorization server-side (`is_channel_member` / `is_conversation_participant`) — never trust a
  client-supplied room id.
- *Acks.* Returning a dict from a handler becomes the client's `emitWithAck` response — how the
  client learns "joined" or "forbidden" for a specific request (vs a broadcast to everyone).
- *WebSocket-only transport* (client sets `transports: ['websocket']`) skips HTTP long-polling, so
  we won't need sticky sessions when we scale to multiple gateway nodes (Phase 7).

**Explicitly not here.** No message send/persist/broadcast (Phase 5); no presence tracking (Phase 7).
Rooms are wired, but nothing is emitted *into* them yet.

**Key concepts.** Socket.IO vs raw WebSocket (rooms, acks, reconnection on top of the WS transport),
the HTTP→WS upgrade handshake, handshake auth, server-side session per `sid`, rooms/namespaces,
connection lifecycle (`connect`/`disconnect`), `ConnectionRefusedError`.

**Decisions / alternatives.** `ASGIApp(other_asgi_app=…)` wrapper over mounting at a subpath (cleaner
paths, lifespan forwarding). Handlers open their own DB session (no FastAPI DI inside Socket.IO).
Testing: live server + real `AsyncClient` (needs `aiohttp`) over trying to fake the WS transport.

**Run / test.**
```bash
uv run uvicorn app.main:socket_app --reload --port 8000   # combined REST + Socket.IO
uv run pytest -q                                           # 11 tests (4 DB + 5 API + 2 socket)
```
Browser check (signed in): load the socket.io client, `io(url, {auth:{token}, transports:['websocket']})`,
then `emitWithAck('ping:test')` / `'channel:join'`.

**Interview questions.** What does the WebSocket handshake upgrade from? Why authenticate at connect
instead of per-message? What do Socket.IO rooms give you that raw WS doesn't? Acks vs broadcasts?
Why WebSocket-only transport for horizontal scaling?
