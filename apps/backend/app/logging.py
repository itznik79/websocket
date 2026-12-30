"""Logging setup.

Phase 1 uses the standard library with a concise, structured-ish formatter. Phase 10 upgrades
this to fully structured logs (e.g. structlog) with request/socket/user context + OpenTelemetry.
"""

import logging

_CONFIGURED = False


def configure_logging(level: str = "INFO") -> None:
    """Configure root logging once. Idempotent so repeated calls are safe."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)-8s %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a named logger."""
    return logging.getLogger(name)
