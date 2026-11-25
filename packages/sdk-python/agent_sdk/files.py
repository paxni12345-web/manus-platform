"""Presigned file upload and streaming download helpers."""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from agent_sdk.models import FileRef, PresignedUpload, SignedUrl

if TYPE_CHECKING:
    from agent_sdk.async_client import AsyncClient
    from agent_sdk.client import Client


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class SyncFilesResource:
    """Synchronous file operations: list, presigned upload, and streaming download."""

    def __init__(self, client: Client) -> None:
        self._client = client

    def list(self, task_id: str, *, deliverables_only: bool = False) -> list[FileRef]:
        """List files belonging to a task."""
        params = {"deliverables_only": "true"} if deliverables_only else None
        data = self._client._request("GET", f"/v1/tasks/{task_id}/files", params=params)
        raw_files = data.get("files", []) if isinstance(data, dict) else []
        return [FileRef.model_validate(item) for item in raw_files]

    def get_download_url(self, file_id: str) -> SignedUrl:
        """Obtain a signed download URL for ``file_id``."""
        data = self._client._request("GET", f"/v1/files/{file_id}")
        return SignedUrl.model_validate(data)

    def download_iter(
        self, file_id: str, *, chunk_size: int = 65536
    ) -> Iterator[bytes]:
        """Stream raw file bytes in chunks."""
        with self._client._stream(
            "GET", f"/v1/files/{file_id}", params={"download": "true"}
        ) as resp:
            yield from resp.iter_bytes(chunk_size=chunk_size)

    def download(self, file_id: str, dest: Path | str | None = None) -> bytes:
        """Download file bytes, optionally writing them to ``dest``."""
        chunks = list(self.download_iter(file_id))
        content = b"".join(chunks)
        if dest is not None:
            Path(dest).write_bytes(content)
        return content

    def upload_bytes(
        self,
        *,
        filename: str,
        content: bytes,
        mime: str = "application/octet-stream",
        task_id: str | None = None,
    ) -> FileRef:
        """Upload raw bytes via the 3-step presigned upload flow."""
        pre_raw = self._client._request(
            "POST",
            "/v1/uploads",
            json={"filename": filename, "mime": mime, "size_bytes": len(content)},
        )
        pre = PresignedUpload.model_validate(pre_raw)
        self._client._request(
            "PUT",
            f"/v1/uploads/{pre.file_id}/bytes",
            content=content,
            headers={"Content-Type": mime},
        )
        params = {"task_id": task_id} if task_id else None
        done = self._client._request(
            "POST",
            f"/v1/uploads/{pre.file_id}/complete",
            json={"sha256": _sha256_hex(content)},
            params=params,
        )
        return FileRef.model_validate(done)


class AsyncFilesResource:
    """Asynchronous file operations: list, presigned upload, and streaming download."""

    def __init__(self, client: AsyncClient) -> None:
        self._client = client

    async def list(
        self, task_id: str, *, deliverables_only: bool = False
    ) -> list[FileRef]:
        """List files belonging to a task."""
        params = {"deliverables_only": "true"} if deliverables_only else None
        data = await self._client._request(
            "GET", f"/v1/tasks/{task_id}/files", params=params
        )
        raw_files = data.get("files", []) if isinstance(data, dict) else []
        return [FileRef.model_validate(item) for item in raw_files]

    async def get_download_url(self, file_id: str) -> SignedUrl:
        """Obtain a signed download URL for ``file_id``."""
        data = await self._client._request("GET", f"/v1/files/{file_id}")
        return SignedUrl.model_validate(data)

    async def download_iter(
        self, file_id: str, *, chunk_size: int = 65536
    ) -> AsyncIterator[bytes]:
        """Stream raw file bytes in chunks."""
        async with self._client._stream(
            "GET", f"/v1/files/{file_id}", params={"download": "true"}
        ) as resp:
            async for chunk in resp.aiter_bytes(chunk_size=chunk_size):
                yield chunk

    async def download(self, file_id: str, dest: Path | str | None = None) -> bytes:
        """Download file bytes, optionally writing them to ``dest``."""
        chunks: list[bytes] = []
        async for chunk in self.download_iter(file_id):
            chunks.append(chunk)
        content = b"".join(chunks)
        if dest is not None:
            await asyncio.to_thread(Path(dest).write_bytes, content)
        return content

    async def upload_bytes(
        self,
        *,
        filename: str,
        content: bytes,
        mime: str = "application/octet-stream",
        task_id: str | None = None,
    ) -> FileRef:
        """Upload raw bytes via the 3-step presigned upload flow."""
        pre_raw = await self._client._request(
            "POST",
            "/v1/uploads",
            json={"filename": filename, "mime": mime, "size_bytes": len(content)},
        )
        pre = PresignedUpload.model_validate(pre_raw)
        await self._client._request(
            "PUT",
            f"/v1/uploads/{pre.file_id}/bytes",
            content=content,
            headers={"Content-Type": mime},
        )
        params = {"task_id": task_id} if task_id else None
        done = await self._client._request(
            "POST",
            f"/v1/uploads/{pre.file_id}/complete",
            json={"sha256": _sha256_hex(content)},
            params=params,
        )
        return FileRef.model_validate(done)
