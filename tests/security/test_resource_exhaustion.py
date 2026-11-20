"""Security exploit tests for fork bombs, disk fill, RAM limits, and isolation."""

from __future__ import annotations

import asyncio
import io
import tarfile
import zipfile
from pathlib import Path

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox import ExecRequest, ResourceLimits, SandboxSpec
from packages.sandbox.providers.docker import build_docker_run_kwargs
from packages.sandbox.toolserver.services.process_supervisor import ProcessSupervisor
from packages.sandbox.toolserver.services.pty_sessions import (
    PtySessionManager,
    RingTextBuffer,
)
from packages.sandbox.toolserver.services.workspace_snapshot import (
    SnapshotError,
    restore_workspace_snapshot,
)
from packages.security.command_policy import enforce_command_policy
from packages.security.content_limits import (
    validate_attachment_count,
    validate_file_size,
)
from packages.security.upload_scanner import scan_upload


def test_fork_bombs_blocked_and_container_cgroup_limits_enforced() -> None:
    """Fork bombs fail command policy; Docker kwargs enforce pids/CPU/RAM/disk."""
    for bomb in (
        ":(){ :|:& };:",
        "bomb(){ bomb|bomb& };bomb",
        "while true; do sleep 10 & done",
        "python3 -c 'import os; [os.fork() for _ in range(999)]'",
    ):
        with pytest.raises(AppError) as exc_info:
            enforce_command_policy(bomb)
        assert exc_info.value.code == ErrorCode.TOOL_POLICY_DENIED

    spec = SandboxSpec(
        image="manus/sandbox:latest",
        limits=ResourceLimits(
            cpu_cores=1.5, memory_mb=1024, pids_limit=128, disk_mb=2048
        ),
    )
    kwargs = build_docker_run_kwargs("01ARZ3NDEKTSV4RRFFQ69G5FAV", "t_res", spec)
    assert kwargs["pids_limit"] == 128
    assert kwargs["mem_limit"] == "1024m"
    assert kwargs["memswap_limit"] == "1024m"  # swap disabled
    assert kwargs["nano_cpus"] == 1_500_000_000
    assert "size=2048m" in kwargs["tmpfs"]["/workspace"]


def test_zip_bomb_tar_bomb_and_size_limits_rejected(tmp_path: Path) -> None:
    """Zip bombs, excessive tar extraction bytes, and giant uploads are rejected."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("zeros.txt", b"\x00" * 500_000)

    with pytest.raises(AppError) as zip_exc:
        scan_upload(
            "bomb.zip",
            buf.getvalue(),
            max_uncompressed_bytes=100_000,
            max_compression_ratio=20.0,
        )
    assert zip_exc.value.code == ErrorCode.VALIDATION_ERROR

    with pytest.raises(AppError):
        validate_file_size(100_000_000)
    with pytest.raises(AppError):
        validate_attachment_count(50)

    tar_path = tmp_path / "diskfill.tar"
    with tarfile.open(tar_path, "w:") as tf:
        payload = b"A" * 16_384
        info = tarfile.TarInfo("big.bin")
        info.size = len(payload)
        tf.addfile(info, io.BytesIO(payload))

    with pytest.raises(SnapshotError):
        restore_workspace_snapshot(
            tar_path, tmp_path / "restore_target", max_restore_bytes=4096
        )


def test_output_flood_and_timeout_isolated_between_sandboxes(tmp_path: Path) -> None:
    """Hanging/noisy workload in sandbox A is capped/killed; sandbox B runs cleanly."""
    ring = RingTextBuffer(max_chars=1024)
    ring.append("A" * 5000)
    out, _cursor = ring.read_from(0, max_chars=2048)
    assert len(out) == 1024

    pty_mgr = PtySessionManager(workspace_root=tmp_path / "pty", max_sessions=1)
    assert pty_mgr.max_sessions == 1

    sbx_a = ProcessSupervisor(workspace_root=tmp_path / "sbx_a", max_output_bytes=512)
    sbx_b = ProcessSupervisor(workspace_root=tmp_path / "sbx_b", max_output_bytes=4096)

    async def _run() -> None:
        noisy = await sbx_a.run(
            ExecRequest(
                command="python3 -c \"print('Z' * 5000)\"",
                cwd="/workspace",
                timeout_s=5,
            )
        )
        assert len(noisy.stdout.encode("utf-8")) <= 600
        assert "[output truncated]" in noisy.stdout

        hung = await sbx_a.run(
            ExecRequest(command="sleep 10", cwd="/workspace", timeout_s=1)
        )
        assert hung.timed_out is True and hung.exit_code == 124

        healthy = await sbx_b.run(
            ExecRequest(command="echo sandbox-b-ok", cwd="/workspace", timeout_s=5)
        )
        assert healthy.exit_code == 0 and healthy.stdout.strip() == "sandbox-b-ok"

    asyncio.run(_run())
