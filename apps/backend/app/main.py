"""FastAPI application entrypoint.

Phase 1: a minimal app factory with a health endpoint and CORS. Later phases add the database,
REST routers, Clerk auth, and the Socket.IO gateway — all wired through this factory.
"""

from contextlib import asynccontextmanager

import socketio
from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.db import check_db, dispose_engine
from app.logging import configure_logging, get_logger
from app.routers import channels, conversations, me
from app.socket import create_socket_server

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown hooks. The DB engine is created lazily on first use and disposed here."""
    settings: Settings = app.state.settings
    logger.info("Starting %s (env=%s)", settings.app_name, settings.environment)
    yield
    await dispose_engine()
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    """Application factory. Keeps construction testable and explicit."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/healthz", tags=["health"])
    async def healthz() -> dict[str, str]:
        """Liveness probe: the process is up and serving."""
        return {"status": "ok"}

    @app.get("/readyz", tags=["health"])
    async def readyz(response: Response) -> dict[str, str]:
        """Readiness probe: the process can reach its dependencies (the database)."""
        db_ok = await check_db()
        if not db_ok:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return {"status": "unavailable", "db": "down"}
        return {"status": "ok", "db": "up"}

    app.include_router(me.router)
    app.include_router(channels.router)
    app.include_router(conversations.router)

    return app


app = create_app()

# Socket.IO is mounted as an ASGI wrapper around the FastAPI app: Socket.IO serves /socket.io/*,
# FastAPI serves everything else, and FastAPI's lifespan still runs through the wrapper.
# Run the combined app with: uvicorn app.main:socket_app
sio = create_socket_server()
socket_app = socketio.ASGIApp(sio, other_asgi_app=app)
