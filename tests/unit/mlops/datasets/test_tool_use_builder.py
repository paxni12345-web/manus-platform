"""Unit tests for ToolUseBuilder schema version matching."""

from __future__ import annotations

from packages.mlops.datasets.tool_use_builder import (
    ToolInvocationRecord,
    ToolSchemaSpec,
    ToolUseBuilder,
)


def test_tool_use_requires_exact_schema_version_match() -> None:
    schemas = (ToolSchemaSpec("search_web", "v2", frozenset({"query", "locale"})),)
    builder = ToolUseBuilder(schemas)
    records = (
        ToolInvocationRecord(
            trajectory_id="t-ok",
            prompt="Find VAT rate",
            tool_name="search_web",
            schema_version="v2",
            arguments={"query": "Thailand VAT", "locale": "th-TH"},
            observation="7%",
        ),
        ToolInvocationRecord(
            trajectory_id="t-stale",
            prompt="Find VAT rate",
            tool_name="search_web",
            schema_version="v1",
            arguments={"query": "Thailand VAT"},
            observation="7%",
        ),
    )
    examples = builder.build(records)
    assert len(examples) == 1
    assert examples[0].trajectory_id == "t-ok"
    assert examples[0].schema_version == "v2"
