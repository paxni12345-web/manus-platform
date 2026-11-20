"""Unit tests for UploadService: presigned upload, scan, and /workspace/uploads sync."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest

from apps.api.services.upload_service import UploadService
from packages.config.settings import Settings
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.files import UploadRequest


@pytest.mark.asyncio
async def test_upload_complete_stages_into_workspace_uploads(
    deterministic_env: Any, tmp_workspace: Path
) -> None:
    _ = deterministic_env
    cfg = Settings()
    svc = UploadService(cfg)

    payload = b"id,name,amount\n1,Alice,42.50\n"
    sha = hashlib.sha256(payload).hexdigest()
    req = UploadRequest(
        filename="dataset.csv",
        mime="text/csv",
        size=len(payload),
        sha256=sha,
    )
    presigned = svc.request_presigned_upload(
        req, user_id="usr_alice", plan_id="free", now=1_700_000_000
    )
    assert presigned.storage_key.endswith("/dataset.csv")

    svc.put_uploaded_bytes(presigned.file_id, payload, user_id="usr_alice")
    ref = await svc.complete_upload(
        presigned.file_id,
        user_id="usr_alice",
        plan_id="free",
        sha256=sha,
        task_id="tsk_01",
    )
    assert ref.path == "uploads/dataset.csv"
    assert ref.mime == "text/csv"
    assert ref.sha256 == sha

    # Syncing completed uploads copies bytes into /workspace/uploads/dataset.csv.
    synced = svc.sync_uploads_to_workspace(
        [presigned.file_id], user_id="usr_alice", workspace_dir=tmp_workspace
    )
    assert len(synced) == 1
    assert synced[0] == (tmp_workspace / "uploads" / "dataset.csv").resolve()
    assert synced[0].read_bytes() == payload


@pytest.mark.asyncio
async def test_upload_rejects_disallowed_extension_and_spoofed_binary(
    deterministic_env: Any,
) -> None:
    _ = deterministic_env
    svc = UploadService(Settings())

    with pytest.raises(AppError) as ext_err:
        svc.request_presigned_upload(
            UploadRequest(
                filename="malware.exe",
                mime="application/octet-stream",
                size=128,
            ),
            user_id="usr_alice",
        )
    assert ext_err.value.code == ErrorCode.VALIDATION_ERROR

    # ELF binary disguised as a .pdf is rejected by magic-byte scanner.
    presigned = svc.request_presigned_upload(
        UploadRequest(filename="fake.pdf", mime="application/pdf", size=32),
        user_id="usr_alice",
    )
    with pytest.raises(AppError) as scan_err:
        await svc.complete_upload(
            presigned.file_id,
            user_id="usr_alice",
            data=b"\x7fELF\x02\x01\x01\x00spoofed-elf-binary",
        )
    assert scan_err.value.code == ErrorCode.VALIDATION_ERROR
