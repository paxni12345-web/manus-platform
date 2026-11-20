"""Workspace file listing, signed download URL issuance, and deliverable ZIP archiving.

Callers: apps.api.routers.files, integration tests, and service unit tests.
Constraints: Enforces task ownership (404 on IDOR) and safe Content-Disposition headers.
"""

from __future__ import annotations

import io
import time
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Any

from packages.config.settings import Settings, get_settings
from packages.contracts.api import TaskFilesResponse
from packages.contracts.common import FileId, TaskId, new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.files import (
    FileRef,
    SignedUrl,
    validate_workspace_relative_path,
)
from packages.db.repositories.base import ensure_utc
from packages.security.signed_urls import sign_url, validate_signed_url


@dataclass(frozen=True, slots=True)
class FileDownloadPayload:
    """Resolved file bytes and hardened HTTP response headers for download."""

    file_ref: FileRef
    content: bytes
    headers: dict[str, str]


def _signing_secret(settings: Settings) -> str:
    sec = settings.auth.jwt_secret
    if sec is None or not sec.get_secret_value().strip():
        return "dev-fallback-file-signing-secret-32-bytes!"
    return sec.get_secret_value()


def model_to_file_ref(row: Any) -> FileRef:
    """Convert an ORM FileModel or stub into a validated contract FileRef."""
    created = getattr(row, "created_at", None)
    return FileRef(
        id=FileId(str(row.id)),
        task_id=TaskId(str(row.task_id)),
        path=validate_workspace_relative_path(str(row.path)),
        mime=str(getattr(row, "mime", "application/octet-stream")),
        size=int(getattr(row, "size", 0)),
        storage_key=str(getattr(row, "storage_key", row.path)),
        is_deliverable=bool(getattr(row, "is_deliverable", False)),
        sha256=getattr(row, "sha256", None),
        created_at=ensure_utc(created) if isinstance(created, datetime) else None,
    )


def build_download_headers(filename: str, mime: str, size: int) -> dict[str, str]:
    """Build hardened download headers preventing MIME sniffing and XSS execution."""
    safe_name = (
        PurePosixPath(filename)
        .name.replace('"', "")
        .replace("\r", "")
        .replace("\n", "")
        or "download.bin"
    )
    return {
        "Content-Type": mime or "application/octet-stream",
        "Content-Length": str(max(0, size)),
        "Content-Disposition": f'attachment; filename="{safe_name}"',
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
    }


class FileService:
    """Manages tenant-scoped workspace file listings, signed URLs, and ZIP bundles."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        object_store: dict[str, bytes] | None = None,
    ) -> None:
        self._settings = settings
        self._store: dict[str, bytes] = object_store if object_store is not None else {}

    @property
    def object_store(self) -> dict[str, bytes]:
        """Return backing in-memory object store dictionary."""
        return self._store

    def _cfg(self) -> Settings:
        return self._settings or get_settings()

    async def _require_owned_task(self, uow: Any, *, task_id: str, user_id: str) -> Any:
        task = await uow.tasks.get_for_user(task_id, user_id)
        if task is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found.")
        return task

    async def _require_owned_file(
        self, uow: Any, *, file_id: str, user_id: str
    ) -> FileRef:
        row = await uow.files.get(file_id)
        if row is None:
            raise AppError(ErrorCode.NOT_FOUND_FILE, f"File {file_id!r} not found.")
        task = await uow.tasks.get_for_user(str(row.task_id), user_id)
        if task is None:
            raise AppError(ErrorCode.NOT_FOUND_FILE, f"File {file_id!r} not found.")
        return model_to_file_ref(row)

    async def list_task_files(
        self,
        uow: Any,
        *,
        task_id: str,
        user_id: str,
        deliverables_only: bool = False,
    ) -> TaskFilesResponse:
        """List workspace or deliverable files for a user-owned task."""
        await self._require_owned_task(uow, task_id=task_id, user_id=user_id)
        if deliverables_only:
            rows = await uow.files.list_deliverables(task_id)
        else:
            rows = await uow.files.list_by_task(task_id, latest_only=True)
        return TaskFilesResponse(items=[model_to_file_ref(r) for r in rows])

    async def create_signed_download_url(
        self,
        uow: Any,
        *,
        file_id: str,
        user_id: str,
        ttl_seconds: int | None = None,
        now: int | None = None,
    ) -> SignedUrl:
        """Mint an HMAC-signed download URL after verifying task ownership."""
        ref = await self._require_owned_file(uow, file_id=file_id, user_id=user_id)
        cfg = self._cfg()
        ttl = ttl_seconds or cfg.s3.presign_ttl_seconds
        ts = now if now is not None else int(time.time())
        base = cfg.api_base_url.rstrip("/")
        raw_url = f"{base}/v1/files/{ref.id}?uid={user_id}"
        signed = sign_url(raw_url, secret=_signing_secret(cfg), ttl_seconds=ttl, now=ts)
        return SignedUrl(
            url=signed,
            expires_at=datetime.fromtimestamp(ts + ttl, tz=UTC),
        )

    async def download_file_for_user(
        self,
        uow: Any,
        *,
        file_id: str,
        user_id: str,
        object_store: Mapping[str, bytes] | None = None,
    ) -> FileDownloadPayload:
        """Retrieve file bytes and hardened download headers for an owner."""
        ref = await self._require_owned_file(uow, file_id=file_id, user_id=user_id)
        store = object_store if object_store is not None else self._store
        data = store.get(ref.storage_key, b"")
        headers = build_download_headers(ref.path, ref.mime, len(data) or ref.size)
        return FileDownloadPayload(file_ref=ref, content=data, headers=headers)

    async def download_by_signed_url(
        self,
        uow: Any,
        *,
        file_id: str,
        full_url: str,
        object_store: Mapping[str, bytes] | None = None,
        now: int | None = None,
    ) -> FileDownloadPayload:
        """Verify an HMAC-signed URL and return the corresponding file payload."""
        cfg = self._cfg()
        verified = validate_signed_url(full_url, secret=_signing_secret(cfg), now=now)
        uids = verified.query_params.get("uid", [])
        if not uids:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "Signed file URL is missing principal."
            )
        return await self.download_file_for_user(
            uow, file_id=file_id, user_id=uids[0], object_store=object_store
        )

    async def create_deliverables_zip(
        self,
        uow: Any,
        *,
        task_id: str,
        user_id: str,
        ttl_seconds: int | None = None,
        now: int | None = None,
    ) -> SignedUrl:
        """Bundle task deliverables into a ZIP archive and sign a download URL."""
        await self._require_owned_task(uow, task_id=task_id, user_id=user_id)
        rows = await uow.files.list_deliverables(task_id)
        if not rows:
            rows = await uow.files.list_by_task(task_id, latest_only=True)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for row in rows:
                ref = model_to_file_ref(row)
                payload = self._store.get(ref.storage_key, f"file:{ref.path}".encode())
                zf.writestr(ref.path, payload)

        zip_bytes = buf.getvalue()
        zip_key = f"tasks/{task_id}/bundles/{new_ulid()}/deliverables.zip"
        self._store[zip_key] = zip_bytes

        cfg = self._cfg()
        ttl = ttl_seconds or cfg.s3.presign_ttl_seconds
        ts = now if now is not None else int(time.time())
        base = cfg.api_base_url.rstrip("/")
        raw_url = f"{base}/v1/tasks/{task_id}/files/zip?key={zip_key}&uid={user_id}"
        signed = sign_url(raw_url, secret=_signing_secret(cfg), ttl_seconds=ttl, now=ts)
        return SignedUrl(
            url=signed,
            expires_at=datetime.fromtimestamp(ts + ttl, tz=UTC),
        )


__all__ = [
    "FileDownloadPayload",
    "FileService",
    "build_download_headers",
    "model_to_file_ref",
]
