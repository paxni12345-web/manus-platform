"""Unit tests for `packages.sandbox.toolserver.routers.files`.

Callers: Pytest B09 unit test suite.
Constraints: Tests atomic write/read/edit/list/search plus traversal blocking.
"""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.config import ToolServerConfig


def _client(tmp_path: Path) -> TestClient:
    cfg = ToolServerConfig(auth_token="tok-files", workspace_root=tmp_path)
    return TestClient(create_toolserver_app(cfg))


def test_files_router_blocks_traversal_and_symlink_escape(tmp_path: Path) -> None:
    client = _client(tmp_path)
    headers = {"Authorization": "Bearer tok-files"}

    res = client.get(
        "/files",
        params={"path": "../../etc/passwd"},
        headers=headers,
    )
    assert res.status_code == 403

    put_escape = client.put(
        "/files",
        json={"path": "../outside.txt", "content": "nope"},
        headers=headers,
    )
    assert put_escape.status_code == 403

    outside = tmp_path.parent / "secret_outside.txt"
    outside.write_text("top-secret", encoding="utf-8")
    link = tmp_path / "escape_link.txt"
    link.symlink_to(outside)
    try:
        sym_res = client.get(
            "/files",
            params={"path": "escape_link.txt"},
            headers=headers,
        )
        assert sym_res.status_code == 403
    finally:
        link.unlink(missing_ok=True)
        outside.unlink(missing_ok=True)


def test_files_router_atomic_write_edit_list_and_search(tmp_path: Path) -> None:
    client = _client(tmp_path)
    headers = {"Authorization": "Bearer tok-files"}

    put_res = client.put(
        "/files",
        json={
            "path": "/workspace/notes/todo.txt",
            "content": "alpha\nbeta\ngamma\n",
            "create_dirs": True,
        },
        headers=headers,
    )
    assert put_res.status_code == 200
    assert put_res.json()["path"] == "notes/todo.txt"
    assert not list((tmp_path / "notes").glob(".tmp_*"))

    patch_res = client.patch(
        "/files",
        json={
            "path": "notes/todo.txt",
            "old_text": "beta",
            "new_text": "BETA",
            "replace_all": False,
        },
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["replacements"] == 1

    read_res = client.get(
        "/files",
        params={"path": "notes/todo.txt", "start_line": 1, "end_line": 2},
        headers=headers,
    )
    assert read_res.status_code == 200
    assert read_res.json()["content"] == "alpha\nBETA"
    assert read_res.json()["truncated"] is True

    list_res = client.get(
        "/files/list",
        params={"path": "notes", "recursive": False},
        headers=headers,
    )
    assert list_res.status_code == 200
    assert [e["path"] for e in list_res.json()] == ["notes/todo.txt"]

    search_res = client.post(
        "/files/search",
        json={"pattern": "BETA", "path": "notes"},
        headers=headers,
    )
    assert search_res.status_code == 200
    hits = search_res.json()
    assert len(hits) == 1
    assert hits[0]["line"] == 2
