"""Unit tests for SyncFilesResource and AsyncFilesResource streaming & upload."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import httpx
from agent_sdk.async_client import AsyncClient
from agent_sdk.client import Client


class _ChunkedStream(httpx.SyncByteStream):
    def __init__(self, chunk: bytes, count: int) -> None:
        self._chunk = chunk
        self._count = count

    def __iter__(self) -> Iterator[bytes]:
        for _ in range(self._count):
            yield self._chunk


def test_sync_files_streaming_download_and_upload(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/tasks/t1/files":
            return httpx.Response(
                200,
                json={"files": [{"id": "f1", "filename": "a.bin", "size_bytes": 10}]},
            )
        if request.url.path == "/v1/files/f1" and request.url.params.get("download"):
            return httpx.Response(200, stream=_ChunkedStream(b"x" * 1024, 16))
        if request.url.path == "/v1/files/f1":
            return httpx.Response(200, json={"url": "https://s3.local/f1"})
        if request.url.path == "/v1/uploads":
            return httpx.Response(200, json={"file_id": "f2", "upload_url": "/put"})
        if request.url.path == "/v1/uploads/f2/bytes":
            return httpx.Response(200, json={"ok": True})
        if request.url.path == "/v1/uploads/f2/complete":
            return httpx.Response(
                200, json={"id": "f2", "filename": "up.txt", "size_bytes": 5}
            )
        return httpx.Response(404)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    with Client(base_url="https://api.test", http_client=http) as client:
        assert client.files.list("t1", deliverables_only=True)[0].id == "f1"
        assert client.files.get_download_url("f1").url == "https://s3.local/f1"

        chunks = list(client.files.download_iter("f1", chunk_size=2048))
        assert len(chunks) >= 8
        assert sum(len(c) for c in chunks) == 16 * 1024

        out = tmp_path / "downloaded.bin"
        data = client.files.download("f1", dest=out)
        assert len(data) == 16 * 1024
        assert out.read_bytes() == data

        uploaded = client.files.upload_bytes(
            filename="up.txt", content=b"hello", task_id="t1"
        )
        assert uploaded.id == "f2"


async def test_async_files_streaming_download_and_upload(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/files/f1" and request.url.params.get("download"):
            return httpx.Response(200, content=b"abcdef")
        if request.url.path == "/v1/uploads":
            return httpx.Response(200, json={"file_id": "f3"})
        if request.url.path == "/v1/uploads/f3/bytes":
            return httpx.Response(200, json={"ok": True})
        if request.url.path == "/v1/uploads/f3/complete":
            return httpx.Response(200, json={"id": "f3", "filename": "up.txt"})
        return httpx.Response(404)

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with AsyncClient(base_url="https://api.test", http_client=http) as client:
        dest = tmp_path / "async.bin"
        data = await client.files.download("f1", dest=dest)
        assert data == b"abcdef"
        assert dest.read_bytes() == b"abcdef"
        up = await client.files.upload_bytes(filename="up.txt", content=b"123")
        assert up.id == "f3"
