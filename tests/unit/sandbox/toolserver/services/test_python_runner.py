"""Unit tests for packages/sandbox/toolserver/services/python_runner.py."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from packages.sandbox.toolserver.services.python_runner import PythonRunner


def test_python_runner_stdout_exception_and_agg_env(tmp_workspace: Path) -> None:
    """Executes Python cleanly, enforces MPLBACKEND=Agg, and captures tracebacks."""
    runner = PythonRunner(workspace_root=tmp_workspace, default_timeout_s=10)

    ok = asyncio.run(
        runner.run(
            "import os; print('hello-runner'); print(os.environ['MPLBACKEND'])",
            cwd="/workspace",
        )
    )
    assert ok.exit_code == 0
    assert ok.timed_out is False
    assert "hello-runner" in ok.stdout
    assert "Agg" in ok.stdout

    err = asyncio.run(runner.run("raise RuntimeError('boom-trace')"))
    assert err.exit_code != 0
    assert err.timed_out is False
    assert "Traceback" in err.stderr
    assert "RuntimeError: boom-trace" in err.stderr


def test_python_runner_discovers_artifacts_and_enforces_timeout(
    tmp_workspace: Path,
) -> None:
    """Discovers generated PNG/CSV artifacts and kills timed-out subprocess groups."""
    runner = PythonRunner(workspace_root=tmp_workspace, default_timeout_s=5)
    (tmp_workspace / "old.png").write_bytes(b"preexisting")

    artifact_res = asyncio.run(
        runner.run(
            "from pathlib import Path\n"
            "Path('charts').mkdir(exist_ok=True)\n"
            "Path('charts/plot.png').write_bytes(b'pngdata')\n"
            "Path('summary.csv').write_text('a,b\\n1,2\\n', encoding='utf-8')\n"
        )
    )
    assert artifact_res.exit_code == 0
    assert artifact_res.artifacts == ["charts/plot.png", "summary.csv"]

    timeout_res = asyncio.run(runner.run("import time; time.sleep(5)", timeout_s=1))
    assert timeout_res.timed_out is True
    assert timeout_res.exit_code == 124

    with pytest.raises(PermissionError):
        asyncio.run(runner.run("print(1)", cwd="/etc"))

    with pytest.raises(ValueError):
        asyncio.run(runner.run("print(1)", timeout_s=0))
