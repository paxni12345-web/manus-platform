"""Unit tests for scripts/new_connector.py."""

from __future__ import annotations

import json
from pathlib import Path

from packages.connectors.spec_engine.loader import load_spec
from packages.connectors.spec_engine.spec_lint import lint_spec
from scripts.new_connector import scaffold_connector


def test_scaffold_from_openapi_passes_lint(tmp_path: Path) -> None:
    openapi = {
        "openapi": "3.0.3",
        "info": {"title": "Petstore", "description": "Pets API"},
        "servers": [{"url": "https://petstore.example.com"}],
        "paths": {
            "/pets": {
                "get": {"operationId": "listPets", "summary": "List pets"},
                "post": {"operationId": "createPet", "summary": "Create pet"},
            },
            "/pets/{id}": {
                "delete": {"operationId": "deletePet", "summary": "Delete pet"},
            },
        },
    }
    src = tmp_path / "openapi.json"
    src.write_text(json.dumps(openapi), encoding="utf-8")
    out_root = tmp_path / "ext"

    conn_dir = scaffold_connector(
        connector_id="petstore", source_path=src, out_root=out_root
    )
    spec = load_spec(conn_dir / "spec.yaml")
    assert lint_spec(spec, connector_dir=conn_dir).ok
    assert (conn_dir / "fixtures" / "recorded.json").is_file()
    assert (conn_dir / "tests" / "test_petstore.py").is_file()
    assert (conn_dir / "README.md").is_file()
