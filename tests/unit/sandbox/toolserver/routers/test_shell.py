"""Unit tests for `packages.sandbox.toolserver.routers.shell`.

Callers: Pytest B09 unit test suite.
Constraints: Tests foreground command execution, background job status, and kill.
"""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.config import ToolServerConfig


def _make_async_client(tmp_path: Path) -> httpx.AsyncClient:
    cfg = ToolServerConfig(auth_token="tok-shell", workspace_root=tmp_path)
    app = create_toolserver_app(cfg)
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


@pytest.mark.asyncio
async def test_shell_exec_short_command_and_cwd_confinement(tmp_path: Path) -> None:
    headers = {"Authorization": "Bearer tok-shell"}
    async with _make_async_client(tmp_path) as client:
        res = await client.post(
            "/shell/exec",
            json={"command": "printf 'hello-shell'", "cwd": "/workspace"},
            headers=headers,
        )
        assert res.status_code == 200
        body = res.json()
        assert body["exit_code"] == 0
        assert body["stdout"] == "hello-shell"
        assert body["timed_out"] is False

        escaped = await client.post(
            "/shell/exec",
            json={"command": "pwd", "cwd": "/etc"},
            headers=headers,
        )
        assert escaped.status_code == 403


@pytest.mark.asyncio
async def test_shell_background_job_list_view_and_kill(tmp_path: Path) -> None:
    headers = {"Authorization": "Bearer tok-shell"}
    async with _make_async_client(tmp_path) as client:
        started = await client.post(
            "/shell/exec",
            json={"command": "sleep 30", "background": True},
            headers=headers,
        )
        assert started.status_code == 200
        job_id = started.json()["session_id"]
        assert job_id

        jobs = await client.get("/shell/jobs", headers=headers)
        assert jobs.status_code == 200
        assert any(j["job_id"] == job_id and j["running"] for j in jobs.json())

        view = await client.get(f"/shell/{job_id}/view", headers=headers)
        assert view.status_code == 200
        assert view.json()["alive"] is True

        killed = await client.delete(f"/shell/{job_id}", headers=headers)
        assert killed.status_code == 200
        assert killed.json() == {
            "killed": True,
            "session_id": job_id,
            "kind": "background",
        }

        missing = await client.delete(f"/shell/{job_id}", headers=headers)
        assert missing.status_code == 404
