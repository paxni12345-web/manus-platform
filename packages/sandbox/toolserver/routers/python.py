"""FastAPI router for isolated Python execution inside the sandbox workspace.

Callers: Toolserver FastAPI app assembly and python_exec tool adapter.
Constraints: Uses PythonRunner (MPLBACKEND=Agg, cwd confined, artifact discovery).
"""

from __future__ import annotations

import importlib
from typing import Any

from packages.sandbox.toolserver.schemas import PythonRunRequest, PythonRunResponse
from packages.sandbox.toolserver.services.python_runner import PythonRunner


def build_python_router(runner: PythonRunner) -> Any:
    """Build FastAPI router exposing POST /python/exec."""
    fastapi = importlib.import_module("fastapi")
    http_exc = fastapi.HTTPException
    router: Any = fastapi.APIRouter(prefix="/python", tags=["python"])

    async def python_exec(req: PythonRunRequest) -> PythonRunResponse:
        try:
            outcome = await runner.run(req.code, cwd=req.cwd, timeout_s=req.timeout_s)
        except PermissionError as exc:
            raise http_exc(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise http_exc(status_code=400, detail=str(exc)) from exc
        return PythonRunResponse(
            exit_code=outcome.exit_code,
            stdout=outcome.stdout,
            stderr=outcome.stderr,
            timed_out=outcome.timed_out,
            artifacts=outcome.artifacts,
        )

    router.add_api_route(
        "/exec", python_exec, methods=["POST"], response_model=PythonRunResponse
    )
    return router


__all__ = ["build_python_router"]
