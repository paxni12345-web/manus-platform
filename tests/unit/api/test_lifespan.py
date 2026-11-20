"""Unit tests for apps.api.lifespan resource initialization and full shutdown."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest
from fastapi import FastAPI

from apps.api.lifespan import (
    close_api_resources,
    create_lifespan,
    init_api_resources,
)
from packages.config.settings import Settings


@dataclass
class _CloseTracker:
    """Test double recording sync/async close and dispose calls."""

    name: str
    closed: list[str]
    fail_on_close: bool = False
    mode: str = "aclose"
    client: Any = field(default=None)

    async def aclose(self) -> None:
        self.closed.append(f"{self.name}:aclose")
        if self.fail_on_close and self.mode == "aclose":
            raise RuntimeError(f"{self.name} aclose failed")

    async def dispose(self) -> None:
        self.closed.append(f"{self.name}:dispose")
        if self.fail_on_close and self.mode == "dispose":
            raise RuntimeError(f"{self.name} dispose failed")

    def close(self) -> None:
        self.closed.append(f"{self.name}:close")
        if self.fail_on_close and self.mode == "close":
            raise RuntimeError(f"{self.name} close failed")


async def test_lifespan_initializes_and_closes_all_resources(
    test_settings: Settings,
) -> None:
    """Startup attaches all resources and shutdown closes every one."""
    closed: list[str] = []
    engine = _CloseTracker("db", closed, mode="dispose")
    redis = _CloseTracker("redis", closed, mode="aclose")
    http_client = _CloseTracker("http", closed, mode="aclose")
    s3_inner = _CloseTracker("s3_inner", closed, mode="aclose")
    s3_handle = _CloseTracker("s3", closed, mode="aclose", client=s3_inner)

    lifespan = create_lifespan(
        test_settings,
        engine_factory=lambda _cfg: engine,
        redis_factory=lambda _cfg: redis,
        http_factory=lambda _cfg: http_client,
        s3_factory=lambda _cfg, _stack: s3_handle,
    )
    app = FastAPI(lifespan=lifespan)

    async with lifespan(app):
        assert app.state.settings is test_settings
        assert app.state.db_engine is engine
        assert app.state.session_factory is not None
        assert app.state.redis is redis
        assert app.state.http_client is http_client
        assert app.state.s3_client is s3_handle

    assert "http:aclose" in closed
    assert "s3:aclose" in closed
    assert "s3_inner:aclose" in closed
    assert "redis:aclose" in closed
    assert "db:dispose" in closed
    state: Any = app.state
    assert state.db_engine is None
    assert state.redis is None
    assert state.http_client is None
    assert state.s3_client is None


async def test_lifespan_closes_remaining_resources_on_close_error(
    test_settings: Settings,
) -> None:
    """Failure closing Redis/HTTP must not skip closing DB and S3."""
    closed: list[str] = []
    engine = _CloseTracker("db", closed, mode="dispose")
    redis = _CloseTracker("redis", closed, fail_on_close=True, mode="aclose")
    http_client = _CloseTracker("http", closed, fail_on_close=True, mode="aclose")
    s3_handle = _CloseTracker("s3", closed, mode="aclose")

    app = FastAPI()
    resources = await init_api_resources(
        app,
        test_settings,
        engine_factory=lambda _cfg: engine,
        redis_factory=lambda _cfg: redis,
        http_factory=lambda _cfg: http_client,
        s3_factory=lambda _cfg, _stack: s3_handle,
    )
    await close_api_resources(resources, app)

    assert "http:aclose" in closed
    assert "s3:aclose" in closed
    assert "redis:aclose" in closed
    assert "db:dispose" in closed


async def test_init_cleans_up_on_partial_startup_failure(
    test_settings: Settings,
) -> None:
    """Partial startup errors must clean up earlier initialized clients."""
    closed: list[str] = []
    engine = _CloseTracker("db", closed, mode="dispose")
    redis = _CloseTracker("redis", closed, mode="aclose")
    app = FastAPI()

    def _broken_http(_cfg: Settings) -> Any:
        raise RuntimeError("http init boom")

    with pytest.raises(RuntimeError, match="http init boom"):
        await init_api_resources(
            app,
            test_settings,
            engine_factory=lambda _cfg: engine,
            redis_factory=lambda _cfg: redis,
            http_factory=_broken_http,
        )

    assert "redis:aclose" in closed
    assert "db:dispose" in closed
