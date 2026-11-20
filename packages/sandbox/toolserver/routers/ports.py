"""FastAPI router for listening port inspection, port probes, and workspace snapshots.

Callers: Toolserver FastAPI app assembly and expose_port / checkpoint handlers.
Constraints: Localhost-only port probe; snapshots confined to workspace_root.
"""

from __future__ import annotations

import asyncio
import importlib
from dataclasses import asdict
from typing import Any

from pydantic import BaseModel, Field

from packages.contracts.errors import AppError
from packages.sandbox.toolserver.config import ToolServerConfig
from packages.sandbox.toolserver.schemas import SnapshotCreateRequest, SnapshotResponse
from packages.sandbox.toolserver.services.port_scanner import scan_listening_ports
from packages.sandbox.toolserver.services.workspace_snapshot import (
    SnapshotError,
    create_workspace_snapshot,
    restore_workspace_snapshot,
)
from packages.security.path_guard import resolve_in_workspace


class PortCheckRequest(BaseModel):
    """Request to verify whether a local TCP port is accepting connections."""

    port: int = Field(ge=1, le=65535)
    timeout_s: float = Field(default=1.0, gt=0.0, le=10.0)


async def _probe_localhost_port(port: int, timeout_s: float) -> bool:
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection("127.0.0.1", port), timeout=timeout_s
        )
        writer.close()
        await writer.wait_closed()
    except OSError:
        return False
    except TimeoutError:
        return False
    return True


def build_ports_router(config: ToolServerConfig) -> Any:
    """Build FastAPI router exposing /ports discovery/check and workspace snapshots."""
    fastapi = importlib.import_module("fastapi")
    http_exc = fastapi.HTTPException
    router: Any = fastapi.APIRouter(tags=["ports", "snapshots"])

    async def list_ports() -> dict[str, Any]:
        ports = [asdict(p) for p in scan_listening_ports()]
        return {"ports": ports}

    async def check_port(req: PortCheckRequest) -> dict[str, Any]:
        reachable = await _probe_localhost_port(req.port, req.timeout_s)
        listed = any(
            p.port == req.port for p in scan_listening_ports(exclude_ports=set())
        )
        return {"port": req.port, "reachable": reachable, "listening": listed}

    async def snapshot_create(req: SnapshotCreateRequest) -> SnapshotResponse:
        try:
            rel = req.output_path.removeprefix("/workspace/").strip()
            target = resolve_in_workspace(rel, config.workspace_root)
            manifest = create_workspace_snapshot(
                config.workspace_root,
                target,
                extra_excludes=tuple(req.extra_excludes),
            )
        except AppError as exc:
            raise http_exc(status_code=403, detail=str(exc)) from exc
        except SnapshotError as exc:
            raise http_exc(status_code=400, detail=str(exc)) from exc
        return SnapshotResponse(
            archive_path=manifest.archive_path,
            file_count=manifest.file_count,
            bytes_total=manifest.bytes_total,
        )

    async def snapshot_restore(req: SnapshotCreateRequest) -> SnapshotResponse:
        try:
            rel = req.output_path.removeprefix("/workspace/").strip()
            archive = resolve_in_workspace(rel, config.workspace_root)
            manifest = restore_workspace_snapshot(archive, config.workspace_root)
        except AppError as exc:
            raise http_exc(status_code=403, detail=str(exc)) from exc
        except SnapshotError as exc:
            raise http_exc(status_code=400, detail=str(exc)) from exc
        return SnapshotResponse(
            archive_path=manifest.archive_path,
            file_count=manifest.file_count,
            bytes_total=manifest.bytes_total,
        )

    router.add_api_route("/ports", list_ports, methods=["GET"])
    router.add_api_route("/ports/check", check_port, methods=["POST"])
    router.add_api_route(
        "/snapshots/create",
        snapshot_create,
        methods=["POST"],
        response_model=SnapshotResponse,
    )
    router.add_api_route(
        "/snapshots/restore",
        snapshot_restore,
        methods=["POST"],
        response_model=SnapshotResponse,
    )
    return router


__all__ = ["PortCheckRequest", "build_ports_router"]
