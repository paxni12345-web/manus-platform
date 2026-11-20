"""FastAPI application factory assembling middleware, lifespan, and routers.

Wires OpenAPI metadata, exception handlers, CORS, request/trace IDs,
observability, security headers, rate limiting, and all API routers.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import ValidationError

from apps.api.lifespan import create_lifespan
from apps.api.middleware.cors import CorsMiddleware
from apps.api.middleware.error_handler import (
    ErrorHandlerMiddleware,
    register_exception_handlers,
)
from apps.api.middleware.rate_limit import RateLimitMiddleware
from apps.api.middleware.request_id import RequestIdMiddleware
from apps.api.middleware.security_headers import SecurityHeadersMiddleware
from apps.api.routers import register_routers
from packages.config.settings import Settings, get_settings
from packages.contracts.version import CONTRACT_VERSION
from packages.observability import install_observability_middleware

DEFAULT_API_TITLE = "Manus AI Agent Platform API"
DEFAULT_API_DESCRIPTION = (
    "Autonomous sandboxed agent execution, SSE telemetry, artifact storage, "
    "and workspace replay API."
)


def _try_resolve_settings(settings: Settings | None) -> Settings | None:
    """Return explicit settings or load env settings when available."""
    if settings is not None:
        return settings
    try:
        return get_settings()
    except ValidationError:
        return None


def create_app(
    settings: Settings | None = None,
    *,
    lifespan: Any | None = None,
    include_rate_limit: bool = True,
    title: str = DEFAULT_API_TITLE,
    version: str = CONTRACT_VERSION,
    docs_url: str | None = "/docs",
    redoc_url: str | None = "/redoc",
    openapi_url: str | None = "/openapi.json",
) -> FastAPI:
    """Build and configure the FastAPI application instance."""
    resolved = _try_resolve_settings(settings)
    app_lifespan = lifespan if lifespan is not None else create_lifespan(resolved)

    app = FastAPI(
        title=title,
        description=DEFAULT_API_DESCRIPTION,
        version=version,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        lifespan=app_lifespan,
    )
    if resolved is not None:
        app.state.settings = resolved

    register_exception_handlers(app)

    # Starlette/FastAPI wraps last-added middleware outermost around earlier ones.
    app.add_middleware(ErrorHandlerMiddleware)
    if include_rate_limit:
        app.add_middleware(RateLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    install_observability_middleware(app)
    app.add_middleware(RequestIdMiddleware)
    cors_origins = (
        resolved.cors_origins if resolved is not None else ["http://localhost:3000"]
    )
    app.add_middleware(
        CorsMiddleware,
        allow_origins=cors_origins,
        settings=resolved,
    )

    register_routers(app)
    return app


__all__ = ["DEFAULT_API_DESCRIPTION", "DEFAULT_API_TITLE", "create_app"]
