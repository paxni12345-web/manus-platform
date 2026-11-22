"""Unit tests for scripts/check_connectors.py."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.check_connectors import check_connectors
from scripts.new_connector import scaffold_connector


async def test_check_connectors_passes_complete_and_fails_missing_docs(
    tmp_path: Path,
) -> None:
    openapi = {
        "openapi": "3.0.3",
        "info": {"title": "Demo", "description": "Demo API"},
        "servers": [{"url": "https://api.example.com"}],
        "paths": {"/ping": {"get": {"operationId": "ping", "summary": "Ping"}}},
    }
    src = tmp_path / "openapi.json"
    src.write_text(json.dumps(openapi), encoding="utf-8")
    ext_dir = tmp_path / "ext"

    conn_dir = scaffold_connector(
        connector_id="demo_api", source_path=src, out_root=ext_dir
    )
    ok_report = await check_connectors(ext_dir)
    assert ok_report.ok
    assert ok_report.checked == 1

    (conn_dir / "README.md").unlink()
    fail_report = await check_connectors(ext_dir)
    assert not fail_report.ok
    assert any("missing docs" in msg for msg in fail_report.failures)
