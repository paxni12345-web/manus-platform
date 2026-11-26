"""Unit tests for scripts.gen_sdks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scripts.gen_sdks import main, sync_sdks


def _mini_spec() -> dict[str, Any]:
    return {
        "openapi": "3.1.0",
        "info": {"title": "Mini API", "version": "1.0.0"},
        "paths": {
            "/v1/tasks": {
                "get": {
                    "operationId": "list_tasks",
                    "tags": ["tasks"],
                    "responses": {"200": {}},
                },
            }
        },
        "components": {
            "schemas": {
                "Task": {
                    "type": "object",
                    "required": ["id"],
                    "properties": {"id": {"type": "string"}},
                }
            }
        },
    }


def test_gen_sdks_is_idempotent_and_detects_drift(tmp_path: Path) -> None:
    spec_path = tmp_path / "openapi.json"
    spec_path.write_text(json.dumps(_mini_spec()), encoding="utf-8")
    out_dir = tmp_path / "out"

    clean1, drifted1 = sync_sdks(
        out_dir, spec_source=spec_path, languages=["python", "go"], check=False
    )
    assert not clean1
    assert len(drifted1) > 0

    # Second run with --check must report zero drift
    assert (
        main(
            [
                "--spec",
                str(spec_path),
                "--out-dir",
                str(out_dir),
                "--lang",
                "python,go",
                "--check",
            ]
        )
        == 0
    )

    # Manual edit triggers drift failure without modifying disk
    target = out_dir / "python" / "models.py"
    target.write_text("# manual edit\n", encoding="utf-8")
    assert (
        main(
            [
                "--spec",
                str(spec_path),
                "--out-dir",
                str(out_dir),
                "--lang",
                "python,go",
                "--check",
            ]
        )
        == 1
    )
    assert target.read_text(encoding="utf-8") == "# manual edit\n"
