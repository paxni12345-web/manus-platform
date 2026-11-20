"""Unit tests for packages/llm/tool_schema_converter.py."""

from __future__ import annotations

import pytest

from packages.contracts.tool import ToolSpec
from packages.llm.tool_schema_converter import (
    convert_tools_for_provider,
    normalize_json_schema,
    to_anthropic_tools,
    to_gemini_schema,
    to_gemini_tools,
    to_openai_tools,
)


def _complex_spec() -> ToolSpec:
    return ToolSpec(
        name="create_report",
        description="Generate structured report",
        json_schema={
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "$defs": {
                "Item": {
                    "type": "object",
                    "properties": {"title": {"type": "string", "default": "N/A"}},
                    "additionalProperties": False,
                }
            },
            "type": "object",
            "properties": {
                "kind": {"const": "summary"},
                "item": {
                    "anyOf": [{"$ref": "#/$defs/Item"}, {"type": "null"}],
                },
            },
            "required": ["kind"],
            "additionalProperties": False,
        },
    )


@pytest.mark.unit
def test_normalize_json_schema_inlines_refs_and_strips_meta() -> None:
    """Resolves local $defs/$ref and strips $schema/$id/$defs/examples."""
    norm = normalize_json_schema(_complex_spec().json_schema)
    assert "$schema" not in norm
    assert "$defs" not in norm
    any_of = norm["properties"]["item"]["anyOf"]
    assert any_of[0]["type"] == "object"
    assert "title" in any_of[0]["properties"]


@pytest.mark.unit
def test_to_gemini_schema_handles_nullable_const_and_forbidden_keys() -> None:
    """Strips unsupported keys and converts const/anyOf null to Gemini dialect."""
    gem = to_gemini_schema(_complex_spec().json_schema)
    assert "additionalProperties" not in gem
    assert gem["properties"]["kind"] == {"type": "object", "enum": ["summary"]} or gem[
        "properties"
    ]["kind"]["enum"] == ["summary"]
    item_schema = gem["properties"]["item"]
    assert item_schema["nullable"] is True
    assert item_schema["type"] == "object"
    assert "default" not in item_schema["properties"]["title"]


@pytest.mark.unit
def test_convert_tools_for_all_providers_and_cache_marker() -> None:
    """Dispatches conversion for anthropic, gemini, and openai-compat cleanly."""
    specs = [_complex_spec()]

    anth = convert_tools_for_provider(specs, "anthropic", cache_last=True)
    assert anth == to_anthropic_tools(specs, cache_last=True)
    assert anth[0]["cache_control"] == {"type": "ephemeral"}
    assert "input_schema" in anth[0]

    gem = convert_tools_for_provider(specs, "gemini")
    assert gem == to_gemini_tools(specs)
    assert "function_declarations" in gem[0]

    oai = convert_tools_for_provider(specs, "openai_compat")
    assert oai == to_openai_tools(specs)
    assert oai[0]["type"] == "function"
    assert oai[0]["function"]["name"] == "create_report"

    with pytest.raises(ValueError, match="Unsupported provider"):
        convert_tools_for_provider(specs, "unknown")
