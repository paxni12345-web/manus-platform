"""Unit tests for tools.sdkgen.resource_emitter."""

from __future__ import annotations

import ast
from typing import Any

from tools.sdkgen.naming import SUPPORTED_LANGUAGES
from tools.sdkgen.resource_emitter import emit_resources


def _sample_spec() -> dict[str, Any]:
    return {
        "openapi": "3.1.0",
        "info": {"title": "Agent API", "version": "1.0.0"},
        "paths": {
            "/v1/tasks": {
                "get": {
                    "operationId": "list_tasks",
                    "tags": ["tasks"],
                    "summary": "List tasks",
                    "parameters": [{"name": "cursor", "in": "query"}],
                    "responses": {"200": {}},
                },
                "post": {
                    "operationId": "create_task",
                    "tags": ["tasks"],
                    "summary": "Create task",
                    "requestBody": {
                        "content": {"application/json": {"schema": {"type": "object"}}}
                    },
                    "responses": {"200": {}},
                },
            },
            "/v1/files/{file_id}": {
                "get": {
                    "operationId": "get_file",
                    "tags": ["files"],
                    "parameters": [{"name": "file_id", "in": "path"}],
                    "responses": {"200": {}},
                }
            },
        },
        "components": {"schemas": {}},
    }


def test_emit_resources_covers_all_declared_operations() -> None:
    spec = _sample_spec()
    for lang in SUPPORTED_LANGUAGES:
        resources = emit_resources(spec, lang)
        assert set(resources) == {"tasks", "files"}
        tasks_code = resources["tasks"]
        files_code = resources["files"]
        assert "list" in tasks_code.lower()
        assert "create" in tasks_code.lower()
        assert "idempotency" in tasks_code.lower()
        assert "get" in files_code.lower()
        if lang == "python":
            ast.parse(tasks_code)
            ast.parse(files_code)
