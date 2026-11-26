"""Unit tests for tools.sdkgen.events_union."""

from __future__ import annotations

import ast

from tools.sdkgen.events_union import DEFAULT_EVENT_VARIANTS, emit_events_union
from tools.sdkgen.naming import SUPPORTED_LANGUAGES


def test_events_union_includes_unknown_variant_in_all_languages() -> None:
    for lang in SUPPORTED_LANGUAGES:
        code = emit_events_union(DEFAULT_EVENT_VARIANTS, lang)
        assert "unknown" in code.lower()
        assert "TaskCreated" in code or "taskCreated" in code


def test_python_events_union_handles_unknown_event_safely() -> None:
    code = emit_events_union(DEFAULT_EVENT_VARIANTS, "python")
    ast.parse(code)
    ns: dict[str, object] = {}
    exec(compile(code, "<events_union>", "exec"), ns)  # noqa: S102
    parse_event = ns["parse_event"]
    assert callable(parse_event)
    evt = parse_event({"type": "future.new_event", "extra": 123})
    assert evt.type == "future.new_event"
    known = parse_event({"type": "task.created"})
    assert known.type == "task.created"
