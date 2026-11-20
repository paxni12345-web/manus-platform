"""FastAPI backend application package exports.

Callers: apps.api.main, uvicorn/ASGI entrypoints, tests.
Constraints: Re-export barrel without heavy runtime side effects on import.
"""

from apps.api.sse import (
    DEFAULT_KEEPALIVE_SECONDS,
    DEFAULT_RETRY_MS,
    HEARTBEAT_FRAME,
    encode_heartbeat,
    encode_retry_directive,
    encode_sse_event,
    encode_sse_frame,
    with_keepalive,
)

__all__ = [
    "DEFAULT_KEEPALIVE_SECONDS",
    "DEFAULT_RETRY_MS",
    "HEARTBEAT_FRAME",
    "encode_heartbeat",
    "encode_retry_directive",
    "encode_sse_event",
    "encode_sse_frame",
    "with_keepalive",
]
