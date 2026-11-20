"""Unit tests for packages/sandbox/toolserver/routers/python.py."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from packages.sandbox.toolserver.routers.python import build_python_router
from packages.sandbox.toolserver.services.python_runner import PythonRunner


def test_python_router_exec_stdout_exception_timeout_and_cwd(
    tmp_workspace: Path,
) -> None:
    """POST /python/exec handles stdout, exceptions, timeouts, and error codes."""
    app = FastAPI()
    app.include_router(build_python_router(PythonRunner(workspace_root=tmp_workspace)))
    client = TestClient(app)

    ok = client.post("/python/exec", json={"code": "print(6 * 7)"})
    assert ok.status_code == 200
    assert ok.json()["exit_code"] == 0
    assert ok.json()["stdout"].strip() == "42"
    assert ok.json()["timed_out"] is False

    err = client.post("/python/exec", json={"code": "1 / 0"})
    assert err.status_code == 200
    assert err.json()["exit_code"] != 0
    assert "ZeroDivisionError" in err.json()["stderr"]

    timed = client.post(
        "/python/exec",
        json={"code": "import time; time.sleep(4)", "timeout_s": 1},
    )
    assert timed.status_code == 200
    assert timed.json()["timed_out"] is True
    assert timed.json()["exit_code"] == 124

    escaped = client.post("/python/exec", json={"code": "print(1)", "cwd": "/etc"})
    assert escaped.status_code == 403
