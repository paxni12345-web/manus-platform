"""Unit tests for `packages.sandbox.toolserver.services.process_supervisor`.

Callers: Pytest B09 unit test suite.
Constraints: Tests timeout cleanup, process-group child termination, output caps.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest

from packages.contracts.sandbox import ExecRequest
from packages.sandbox.toolserver.services.process_supervisor import ProcessSupervisor


@pytest.mark.asyncio
async def test_supervisor_timeout_kills_process_and_truncates_output(
    tmp_path: Path,
) -> None:
    sup = ProcessSupervisor(workspace_root=tmp_path, max_output_bytes=200)
    res = await sup.run(
        ExecRequest(
            command="python3 -c \"print('x' * 1000)\"",
            cwd="/workspace",
            timeout_s=5,
        )
    )
    assert res.exit_code == 0
    assert "...[output truncated]" in res.stdout

    timed = await sup.run(
        ExecRequest(command="sleep 10", cwd="/workspace", timeout_s=1)
    )
    assert timed.timed_out is True
    assert timed.exit_code == 124


@pytest.mark.asyncio
async def test_supervisor_kill_job_kills_child_process_group(tmp_path: Path) -> None:
    sup = ProcessSupervisor(workspace_root=tmp_path)
    pid_file = tmp_path / "child.pid"
    job = await sup.start_background(
        ExecRequest(
            command=f"sh -c 'sleep 30 & echo $! > {pid_file}; wait'",
            cwd="/workspace",
        )
    )

    for _ in range(30):
        if pid_file.exists() and pid_file.read_text(encoding="utf-8").strip():
            break
        await asyncio.sleep(0.05)

    assert pid_file.exists()
    child_pid = int(pid_file.read_text(encoding="utf-8").strip())

    killed = await sup.kill_job(job.job_id)
    assert killed is True
    await asyncio.sleep(0.1)

    with pytest.raises(ProcessLookupError):
        os.kill(child_pid, 0)
