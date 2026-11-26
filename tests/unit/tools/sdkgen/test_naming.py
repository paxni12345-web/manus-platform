"""Unit tests for tools.sdkgen.naming."""

from __future__ import annotations

import pytest

from tools.sdkgen.naming import (
    SUPPORTED_LANGUAGES,
    format_field_name,
    format_method_name,
    format_type_name,
    normalize_lang,
    safe_identifier,
    to_camel_case,
    to_pascal_case,
    to_snake_case,
)


def test_case_conversions() -> None:
    assert to_snake_case("createTaskItem") == "create_task_item"
    assert to_camel_case("create_task_item") == "createTaskItem"
    assert to_pascal_case("create_task_item") == "CreateTaskItem"
    assert to_snake_case("123_start") == "_123_start"


def test_normalize_lang_aliases() -> None:
    assert normalize_lang("dotnet") == "csharp"
    assert normalize_lang("typescript") == "ts"
    with pytest.raises(ValueError, match="Unsupported"):
        normalize_lang("brainfuck")


def test_reserved_words_are_escaped_across_languages() -> None:
    for lang in SUPPORTED_LANGUAGES:
        escaped_type = safe_identifier("type", lang, style="snake")
        assert escaped_type != "type"
        escaped_class = safe_identifier("class", lang, style="snake")
        assert escaped_class != "class"

    assert safe_identifier("type", "rust", style="snake") == "r#type"
    assert safe_identifier("type", "python", style="snake") == "type_"
    assert safe_identifier("class", "swift", style="camel") == "`class`"


def test_language_formatting_conventions() -> None:
    assert format_field_name("task_id", "python") == "task_id"
    assert format_field_name("task_id", "ts") == "taskId"
    assert format_field_name("task_id", "go") == "TaskId"
    assert format_method_name("create_task", "java") == "createTask"
    assert format_type_name("task_item", "csharp") == "TaskItem"
