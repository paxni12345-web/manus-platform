"""Unit tests for tools.sdkgen.model_emitter."""

from __future__ import annotations

import ast
from typing import Any

from tools.sdkgen.model_emitter import emit_all_languages, emit_models

_EIGHT_NEW_LANGS = ("go", "rust", "java", "kotlin", "swift", "csharp", "php", "ruby")


def _sample_spec() -> dict[str, Any]:
    return {
        "openapi": "3.1.0",
        "info": {"title": "Agent API", "version": "1.0.0"},
        "paths": {},
        "components": {
            "schemas": {
                "TaskStatus": {
                    "type": "string",
                    "enum": ["pending", "running", "done"],
                },
                "Task": {
                    "type": "object",
                    "required": ["id", "type"],
                    "properties": {
                        "id": {"type": "string"},
                        "type": {"type": "string"},
                        "status": {"$ref": "#/components/schemas/TaskStatus"},
                        "tags": {"type": "array", "items": {"type": "string"}},
                        "note": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                    },
                },
                "AnyResult": {"oneOf": [{"$ref": "#/components/schemas/Task"}]},
            }
        },
    }


def test_emit_models_for_all_eight_new_languages() -> None:
    spec = _sample_spec()
    for lang in _EIGHT_NEW_LANGS:
        code = emit_models(spec, lang)
        assert "Task" in code
        assert "TaskStatus" in code
        assert "AnyResult" in code
        assert len(code.strip()) > 30


def test_emit_models_python_parses_with_ast_and_escapes_reserved() -> None:
    all_out = emit_all_languages(_sample_spec())
    assert set(all_out) == {"python", "ts", *_EIGHT_NEW_LANGS}
    ast.parse(all_out["python"])
    assert "type_:" in all_out["python"]
    assert "r#type:" in all_out["rust"]
