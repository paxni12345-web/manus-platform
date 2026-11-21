"""Unit tests for packages/sandbox/toolserver/routers/recordings.py."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from packages.sandbox.toolserver.routers.recordings import build_recordings_router


def test_recordings_router_lists_streams_and_enforces_path_guard(
    tmp_path: Path,
) -> None:
    """Lists MP4/HAR files, streams valid files, and blocks invalid/traversal."""
    (tmp_path / "sess.mp4").write_bytes(b"mp4bytes")
    (tmp_path / "secret.txt").write_text("nope", encoding="utf-8")

    app = FastAPI()
    app.include_router(build_recordings_router(tmp_path))
    client = TestClient(app)

    assert client.get("/recordings").json()["recordings"] == ["sess.mp4"]
    resp = client.get("/recordings/sess.mp4")
    assert resp.status_code == 200 and resp.content == b"mp4bytes"

    assert client.get("/recordings/secret.txt").status_code == 400
    assert client.get("/recordings/..%2Fsecret.txt").status_code in (400, 404)
