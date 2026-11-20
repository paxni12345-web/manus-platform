"""Presigned upload issuance, security scanning, and /workspace/uploads staging.

Callers: apps.api.routers.uploads, task startup staging, and upload tests.
Constraints: Enforces plan upload byte caps, MIME sniffing, and zip-bomb checks.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from apps.api.services.quota_service import QuotaService
from packages.config.settings import Settings, get_settings
from packages.contracts.api import PresignedUploadResponse
from packages.contracts.common import FileId, TaskId, new_file_id
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.files import FileRef, UploadRequest
from packages.security.path_guard import resolve_in_workspace
from packages.security.signed_urls import sign_url
from packages.security.upload_scanner import ALLOWED_UPLOAD_EXTENSIONS, scan_upload


@dataclass
class StagedUpload:
    """In-flight or completed upload record tracked by UploadService."""

    file_id: str
    user_id: str
    filename: str
    declared_mime: str
    size: int
    storage_key: str
    workspace_path: str
    expires_at: datetime
    expected_sha256: str | None = None
    detected_mime: str | None = None
    completed: bool = False
    task_id: str | None = None


def _signing_secret(settings: Settings) -> str:
    sec = settings.auth.jwt_secret
    if sec is None or not sec.get_secret_value().strip():
        return "dev-fallback-upload-signing-secret-32-bytes!"
    return sec.get_secret_value()


class UploadService:
    """Orchestrates presigned uploads, security scans, and sandbox staging."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        quota_service: QuotaService | None = None,
        object_store: dict[str, bytes] | None = None,
    ) -> None:
        self._settings = settings
        self._quota = quota_service or QuotaService()
        self._store: dict[str, bytes] = object_store if object_store is not None else {}
        self._staged: dict[str, StagedUpload] = {}

    @property
    def object_store(self) -> dict[str, bytes]:
        """Return backing object store mapping storage_key -> bytes."""
        return self._store

    def _cfg(self) -> Settings:
        return self._settings or get_settings()

    def request_presigned_upload(
        self,
        req: UploadRequest,
        *,
        user_id: str,
        plan_id: str = "free",
        ttl_seconds: int | None = None,
        now: int | None = None,
    ) -> PresignedUploadResponse:
        """Validate filename/quota and issue a signed upload URL."""
        ext = Path(req.filename).suffix.lower()
        if ext not in ALLOWED_UPLOAD_EXTENSIONS:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"File extension {ext or '<none>'!r} is not permitted.",
                details={"filename": req.filename, "extension": ext},
            )
        self._quota.check_upload_size(req.size, plan_id=plan_id)

        cfg = self._cfg()
        ttl = ttl_seconds or cfg.s3.presign_ttl_seconds
        ts = now if now is not None else int(time.time())
        fid = str(new_file_id())
        storage_key = f"uploads/{user_id}/{fid}/{req.filename}"
        ws_path = f"uploads/{req.filename}"
        expires_at = datetime.fromtimestamp(ts + ttl, tz=UTC)

        base = cfg.api_base_url.rstrip("/")
        raw_url = f"{base}/v1/uploads/{fid}/bytes?key={storage_key}"
        upload_url = sign_url(
            raw_url, secret=_signing_secret(cfg), ttl_seconds=ttl, now=ts
        )

        self._staged[fid] = StagedUpload(
            file_id=fid,
            user_id=user_id,
            filename=req.filename,
            declared_mime=req.mime,
            size=req.size,
            storage_key=storage_key,
            workspace_path=ws_path,
            expires_at=expires_at,
            expected_sha256=req.sha256,
        )
        return PresignedUploadResponse(
            file_id=FileId(fid),
            upload_url=upload_url,
            storage_key=storage_key,
            expires_at=expires_at,
        )

    def put_uploaded_bytes(
        self, file_id: str, data: bytes, *, user_id: str | None = None
    ) -> StagedUpload:
        """Store uploaded bytes in the object store prior to completion scan."""
        staged = self._staged.get(file_id)
        if staged is None or (user_id is not None and staged.user_id != user_id):
            raise AppError(ErrorCode.NOT_FOUND_FILE, f"Upload {file_id!r} not found.")
        self._store[staged.storage_key] = data
        return staged

    async def complete_upload(
        self,
        file_id: str,
        *,
        user_id: str,
        plan_id: str = "free",
        data: bytes | None = None,
        sha256: str | None = None,
        task_id: str | None = None,
        uow: Any = None,
        workspace_dir: Path | None = None,
    ) -> FileRef:
        """Scan uploaded bytes, verify checksum/quota, and persist FileRef."""
        staged = self._staged.get(file_id)
        if staged is None or staged.user_id != user_id:
            raise AppError(ErrorCode.NOT_FOUND_FILE, f"Upload {file_id!r} not found.")

        if data is not None:
            self._store[staged.storage_key] = data
        raw = self._store.get(staged.storage_key)
        if raw is None:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"No uploaded payload found for {file_id!r}.",
            )

        spec = self._quota.check_upload_size(len(raw), plan_id=plan_id)
        scan_res = scan_upload(
            staged.filename,
            raw,
            declared_mime=staged.declared_mime,
            max_bytes=spec.max_upload_bytes,
        )

        actual_sha = hashlib.sha256(raw).hexdigest()
        expected = sha256 or staged.expected_sha256
        if expected and expected.strip().lower() != actual_sha:
            self._store.pop(staged.storage_key, None)
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Uploaded payload SHA-256 checksum mismatch.",
            )

        staged.detected_mime = scan_res.detected_mime
        staged.size = scan_res.size_bytes
        staged.expected_sha256 = actual_sha
        staged.completed = True
        staged.task_id = task_id or staged.task_id or "unassigned"

        if workspace_dir is not None:
            target = resolve_in_workspace(staged.workspace_path, workspace_dir)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)

        if uow is not None and task_id is not None and hasattr(uow, "files"):
            if hasattr(uow, "tasks"):
                owned = await uow.tasks.get_for_user(task_id, user_id)
                if owned is None:
                    raise AppError(
                        ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found."
                    )
            await uow.files.upsert_by_path(
                task_id=task_id,
                path=staged.workspace_path,
                mime=scan_res.detected_mime,
                size=scan_res.size_bytes,
                storage_key=staged.storage_key,
                sha256=actual_sha,
                is_deliverable=False,
                file_id=staged.file_id,
            )

        return FileRef(
            id=FileId(staged.file_id),
            task_id=TaskId(staged.task_id),
            path=staged.workspace_path,
            mime=scan_res.detected_mime,
            size=scan_res.size_bytes,
            storage_key=staged.storage_key,
            is_deliverable=False,
            sha256=actual_sha,
            created_at=datetime.now(UTC),
        )

    def sync_uploads_to_workspace(
        self,
        file_ids: Sequence[str],
        *,
        user_id: str,
        workspace_dir: Path,
    ) -> list[Path]:
        """Copy completed user uploads into `<workspace_dir>/uploads/<filename>`."""
        written: list[Path] = []
        for fid in file_ids:
            staged = self._staged.get(fid)
            if staged is None or staged.user_id != user_id or not staged.completed:
                raise AppError(
                    ErrorCode.NOT_FOUND_FILE,
                    f"Completed upload {fid!r} not found for user.",
                )
            raw = self._store.get(staged.storage_key)
            if raw is None:
                raise AppError(
                    ErrorCode.NOT_FOUND_FILE, f"Upload bytes missing for {fid!r}."
                )
            dest = resolve_in_workspace(staged.workspace_path, workspace_dir)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            written.append(dest)
        return written


__all__ = ["StagedUpload", "UploadService"]
