"""Unit tests for tools.sdkgen.openapi_loader."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.sdkgen.openapi_loader import diff_specs, load_openapi, normalize_spec


def _base_spec() -> dict[str, Any]:
    return {
        "openapi": "3.1.0",
        "info": {"title": "Agent API", "version": "1.0.0"},
        "paths": {
            "/v1/tasks": {
                "get": {
                    "operationId": "list_tasks",
                    "tags": ["tasks"],
                    "parameters": [{"name": "cursor", "in": "query"}],
                    "responses": {
                        "200": {
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/TaskPage"}
                                }
                            }
                        }
                    },
                },
                "post": {
                    "operationId": "create_task",
                    "tags": ["tasks"],
                    "requestBody": {
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/CreateTask"}
                            }
                        }
                    },
                    "responses": {
                        "200": {
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/Task"}
                                }
                            }
                        }
                    },
                },
            }
        },
        "components": {
            "schemas": {
                "Task": {
                    "type": "object",
                    "required": ["id", "status"],
                    "properties": {
                        "id": {"type": "string"},
                        "status": {"type": "string"},
                        "title": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                    },
                },
                "CreateTask": {
                    "type": "object",
                    "required": ["prompt"],
                    "properties": {"prompt": {"type": "string"}},
                },
                "TaskPage": {
                    "type": "object",
                    "properties": {
                        "items": {
                            "type": "array",
                            "items": {"$ref": "#/components/schemas/Task"},
                        }
                    },
                },
            }
        },
    }


def test_load_and_normalize_from_file(tmp_path: Path) -> None:
    spec_file = tmp_path / "openapi.json"
    spec_file.write_text(json.dumps(_base_spec()), encoding="utf-8")

    raw = load_openapi(spec_file)
    norm = normalize_spec(raw)
    assert norm.version == "1.0.0"
    assert "Task" in norm.schemas
    assert norm.schemas["Task"].fields["title"].nullable is True
    assert len(norm.operations) == 2
    list_op = next(op for op in norm.operations if op.operation_id == "list_tasks")
    assert list_op.is_paginated is True


def test_diff_detects_breaking_changes() -> None:
    old = _base_spec()
    new = _base_spec()
    # Remove a field and narrow a field type
    del new["components"]["schemas"]["Task"]["properties"]["status"]
    new["components"]["schemas"]["Task"]["properties"]["title"] = {"type": "string"}
    # Remove an operation
    del new["paths"]["/v1/tasks"]["post"]

    changes = diff_specs(old, new)
    kinds = {c.kind for c in changes}
    assert "removed_field" in kinds
    assert "narrowed_field_type" in kinds
    assert "removed_operation" in kinds


def test_diff_allows_additive_changes() -> None:
    old = _base_spec()
    new = _base_spec()
    new["components"]["schemas"]["Task"]["properties"]["priority"] = {"type": "integer"}
    assert diff_specs(old, new) == []
