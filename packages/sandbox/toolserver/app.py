"""FastAPI application factory running inside each isolated sandbox container.

Callers: Sandbox entrypoint (uvicorn packages.sandbox.toolserver.app:app) and tests.
Constraints: ADR-003 forbids packages.db or packages.config.secrets imports cleanly.
"""

from __future__ import annotations

import contextlib
import importlib
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from packages.sandbox.toolserver.auth import build_auth_dependency
from packages.sandbox.toolserver.config import (
    ToolServerConfig,
    load_toolserver_config,
)
from packages.sandbox.toolserver.routers.browser import build_browser_router
from packages.sandbox.toolserver.routers.files import build_files_router
from packages.sandbox.toolserver.routers.health import (
    build_health_router,
    get_metrics_payload,
)
from packages.sandbox.toolserver.routers.ports import build_ports_router
from packages.sandbox.toolserver.routers.python import build_python_router
from packages.sandbox.toolserver.routers.recordings import build_recordings_router
from packages.sandbox.toolserver.routers.shell import build_shell_router
from packages.sandbox.toolserver.routers.takeover import build_takeover_router
from packages.sandbox.toolserver.services.browser_controller import (
    BrowserConfig,
    BrowserController,
)
from packages.sandbox.toolserver.services.file_ops import WorkspaceFileOps
from packages.sandbox.toolserver.services.input_injector import InputInjector
from packages.sandbox.toolserver.services.process_supervisor import ProcessSupervisor
from packages.sandbox.toolserver.services.pty_sessions import PtySessionManager
from packages.sandbox.toolserver.services.python_runner import PythonRunner
from packages.sandbox.toolserver.services.screenshot_stream import ScreenshotStream
from packages.sandbox.toolserver.services.takeover_state import TakeoverStateMachine
from packages.sandbox.toolserver.services.vnc_server import VncServer


@dataclass(slots=True)
class ToolServerState:
    """Runtime service instances owned by the tool-server FastAPI application."""

    config: ToolServerConfig
    pty_manager: PtySessionManager
    supervisor: ProcessSupervisor
    file_ops: WorkspaceFileOps
    browser: BrowserController
    screenshots: ScreenshotStream
    python_runner: PythonRunner


def create_toolserver_app(config: ToolServerConfig | None = None) -> Any:
    """Assemble the FastAPI tool-server with auth, all routers, and graceful cleanup."""
    fastapi = importlib.import_module("fastapi")
    cfg = config or load_toolserver_config()
    cfg.workspace_root.mkdir(parents=True, exist_ok=True)

    state = ToolServerState(
        config=cfg,
        pty_manager=PtySessionManager(
            workspace_root=cfg.workspace_root,
            max_sessions=cfg.max_pty_sessions,
        ),
        supervisor=ProcessSupervisor(
            workspace_root=cfg.workspace_root,
            max_output_bytes=cfg.max_output_bytes,
            max_background_jobs=cfg.max_background_processes,
        ),
        file_ops=WorkspaceFileOps(
            workspace_root=cfg.workspace_root,
            max_read_bytes=cfg.max_file_read_bytes,
        ),
        browser=BrowserController(
            BrowserConfig(
                user_agent=cfg.browser_user_agent,
                max_tabs=cfg.browser_max_tabs,
                action_timeout_ms=min(cfg.default_timeout_s, 30) * 1000,
            )
        ),
        screenshots=ScreenshotStream(),
        python_runner=PythonRunner(
            workspace_root=cfg.workspace_root,
            default_timeout_s=cfg.default_timeout_s,
            max_output_bytes=cfg.max_output_bytes,
        ),
    )

    @contextlib.asynccontextmanager
    async def _lifespan(app_obj: Any) -> AsyncIterator[None]:
        _ = app_obj
        try:
            yield
        finally:
            state.pty_manager.close_all()
            await state.supervisor.cleanup_all()
            await state.browser.close()

    app: Any = fastapi.FastAPI(
        title="Sandbox ToolServer",
        version="1.0.0",
        lifespan=_lifespan,
    )
    app.state.toolserver = state

    auth_dep = build_auth_dependency(cfg)
    protected = [fastapi.Depends(auth_dep)] if cfg.auth_token else []

    # Keep /health and /healthz accessible to container probes; guard /metrics + tools.
    health_router = build_health_router(cfg.workspace_root)
    public_router: Any = fastapi.APIRouter(tags=["health"])
    for route in list(health_router.routes):
        if getattr(route, "path", "") in {"/health", "/healthz"}:
            public_router.routes.append(route)
    app.include_router(public_router)

    async def protected_metrics() -> dict[str, Any]:
        return get_metrics_payload(cfg.workspace_root)

    app.add_api_route(
        "/metrics",
        protected_metrics,
        methods=["GET"],
        dependencies=protected,
        tags=["health"],
    )

    app.include_router(
        build_shell_router(cfg, state.pty_manager, state.supervisor),
        dependencies=protected,
    )
    app.include_router(
        build_files_router(cfg, state.file_ops),
        dependencies=protected,
    )
    app.include_router(
        build_browser_router(state.browser, state.screenshots),
        dependencies=protected,
    )
    app.include_router(
        build_python_router(state.python_runner),
        dependencies=protected,
    )
    app.include_router(build_ports_router(cfg), dependencies=protected)
    takeover_sm = TakeoverStateMachine()
    vnc_srv = VncServer()
    injector = InputInjector(takeover=takeover_sm)
    app.include_router(
        build_takeover_router(
            takeover_sm,
            injector,
            vnc_srv,
            required_token=cfg.auth_token or "",
        )
    )
    app.include_router(
        build_recordings_router(cfg.workspace_root / ".recordings"),
        dependencies=protected,
    )
    return app


def get_app() -> Any:
    """Lazy ASGI app factory entrypoint without side effects on plain module import."""
    return create_toolserver_app()


def __getattr__(name: str) -> Any:
    if name == "app":
        created = create_toolserver_app()
        globals()["app"] = created
        return created
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["ToolServerState", "create_toolserver_app", "get_app"]
