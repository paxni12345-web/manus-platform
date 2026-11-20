"""FastAPI router for sandbox shell execution, PTY sessions, and SSE output streaming.

Callers: Toolserver FastAPI app assembly and shell execution endpoints.
Constraints: Uses pty_sessions and process_supervisor; zero db or secrets imports.
"""

from __future__ import annotations

import asyncio
import importlib
import json
from collections.abc import AsyncIterator
from typing import Any

from packages.sandbox.toolserver.config import ToolServerConfig
from packages.sandbox.toolserver.schemas import (
    BackgroundJobStatus,
    ExecRequest,
    ExecResult,
    PtyOpenRequest,
    PtySessionResponse,
    PtyWriteRequest,
)
from packages.sandbox.toolserver.services.process_supervisor import ProcessSupervisor
from packages.sandbox.toolserver.services.pty_sessions import PtySessionManager


def _pty_response(
    mgr: PtySessionManager, sid: str, cursor: int = 0
) -> PtySessionResponse:
    chunk, next_cur, alive, exit_code = mgr.read(sid, cursor=cursor)
    return PtySessionResponse(
        session_id=sid,
        alive=alive,
        output=chunk,
        cursor=next_cur,
        exit_code=exit_code,
    )


def build_shell_router(
    config: ToolServerConfig,
    pty_manager: PtySessionManager,
    supervisor: ProcessSupervisor,
) -> Any:
    """Build FastAPI router exposing /shell exec, PTY sessions, view/stdin, and kill."""
    fastapi = importlib.import_module("fastapi")
    responses = importlib.import_module("fastapi.responses")
    http_exc = fastapi.HTTPException
    streaming_resp = responses.StreamingResponse
    router: Any = fastapi.APIRouter(prefix="/shell", tags=["shell"])

    async def shell_exec(req: ExecRequest) -> ExecResult:
        if req.background:
            job = await supervisor.start_background(req)
            return ExecResult(exit_code=0, session_id=job.job_id)
        if req.session_id and req.session_id in pty_manager._sessions:
            pty_manager.write(req.session_id, f"{req.command}\n")
            await asyncio.sleep(0.05)
            out, _, _, rc = pty_manager.read(req.session_id)
            return ExecResult(
                exit_code=0 if rc is None else rc,
                stdout=out,
                session_id=req.session_id,
            )
        try:
            return await supervisor.run(req)
        except PermissionError as exc:
            raise http_exc(status_code=403, detail=str(exc)) from exc

    async def shell_open_pty(req: PtyOpenRequest) -> PtySessionResponse:
        try:
            sess = pty_manager.open_session(
                cwd=req.cwd, cols=req.cols, rows=req.rows, shell=req.shell
            )
        except PermissionError as exc:
            raise http_exc(status_code=403, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise http_exc(status_code=429, detail=str(exc)) from exc
        return _pty_response(pty_manager, sess.session_id, cursor=0)

    async def shell_view(session_id: str, cursor: int = 0) -> PtySessionResponse:
        if session_id in pty_manager._sessions:
            return _pty_response(pty_manager, session_id, cursor=cursor)
        job = supervisor.get_job(session_id)
        if job is not None:
            rc = job.process.returncode
            return PtySessionResponse(
                session_id=job.job_id,
                alive=rc is None,
                output="".join(job.output)[cursor:],
                cursor=len("".join(job.output)),
                exit_code=rc,
            )
        raise http_exc(status_code=404, detail=f"Unknown session_id: {session_id}")

    async def shell_stream_output(session_id: str, cursor: int = 0) -> Any:
        if (
            session_id not in pty_manager._sessions
            and supervisor.get_job(session_id) is None
        ):
            raise http_exc(status_code=404, detail=f"Unknown session_id: {session_id}")

        async def _events() -> AsyncIterator[str]:
            pos = cursor
            while session_id in pty_manager._sessions:
                resp = _pty_response(pty_manager, session_id, cursor=pos)
                if resp.output:
                    pos = resp.cursor
                    yield f"data: {json.dumps(resp.model_dump())}\n\n"
                if not resp.alive:
                    break
                await asyncio.sleep(0.1)

        return streaming_resp(_events(), media_type="text/event-stream")

    async def shell_write_stdin(
        session_id: str, req: PtyWriteRequest
    ) -> PtySessionResponse:
        if session_id not in pty_manager._sessions:
            raise http_exc(status_code=404, detail=f"Unknown session_id: {session_id}")
        try:
            pty_manager.write(session_id, req.data)
        except RuntimeError as exc:
            raise http_exc(status_code=409, detail=str(exc)) from exc
        await asyncio.sleep(0.02)
        return _pty_response(pty_manager, session_id, cursor=0)

    async def shell_kill(session_id: str) -> dict[str, Any]:
        if session_id in pty_manager._sessions:
            pty_manager.close_session(session_id)
            return {"killed": True, "session_id": session_id, "kind": "pty"}
        if await supervisor.kill_job(session_id):
            return {"killed": True, "session_id": session_id, "kind": "background"}
        raise http_exc(status_code=404, detail=f"Unknown session_id: {session_id}")

    async def shell_list_jobs() -> list[BackgroundJobStatus]:
        return [
            BackgroundJobStatus(
                job_id=j.job_id,
                pid=j.process.pid or 0,
                command=j.command,
                running=j.process.returncode is None,
                exit_code=j.process.returncode,
                output_tail="".join(j.output)[-2048:],
            )
            for j in supervisor._jobs.values()
        ]

    _ = config
    router.add_api_route(
        "/exec", shell_exec, methods=["POST"], response_model=ExecResult
    )
    router.add_api_route(
        "/sessions", shell_open_pty, methods=["POST"], response_model=PtySessionResponse
    )
    router.add_api_route(
        "/{session_id}/view",
        shell_view,
        methods=["GET"],
        response_model=PtySessionResponse,
    )
    router.add_api_route("/{session_id}/output", shell_stream_output, methods=["GET"])
    router.add_api_route(
        "/{session_id}/stdin",
        shell_write_stdin,
        methods=["POST"],
        response_model=PtySessionResponse,
    )
    router.add_api_route("/{session_id}", shell_kill, methods=["DELETE"])
    router.add_api_route(
        "/jobs",
        shell_list_jobs,
        methods=["GET"],
        response_model=list[BackgroundJobStatus],
    )
    return router


__all__ = ["build_shell_router"]
