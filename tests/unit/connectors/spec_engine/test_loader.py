"""Unit tests for spec_engine.loader duplicate detection and SHA-256 caching."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.connectors.registry import DuplicateConnectorError
from packages.connectors.spec_engine.loader import (
    clear_spec_cache,
    load_all_specs,
    load_spec,
)

_SPEC_TEMPLATE = """spec_version: "1.0"
id: {cid}
name: {name}
base_url: https://api.example.com
tools:
  - name: ping
    description: Ping
    method: GET
    path: /ping
"""


def test_load_spec_caches_by_hash(tmp_path: Path) -> None:
    clear_spec_cache()
    spec_file = tmp_path / "spec.yaml"
    spec_file.write_text(
        _SPEC_TEMPLATE.format(cid="acme", name="Acme"), encoding="utf-8"
    )

    first = load_spec(spec_file)
    second = load_spec(spec_file)
    assert first is second

    spec_file.write_text(
        _SPEC_TEMPLATE.format(cid="acme", name="Acme Updated"), encoding="utf-8"
    )
    third = load_spec(spec_file)
    assert third is not first
    assert third.name == "Acme Updated"


def test_duplicate_id_across_dirs_fails(tmp_path: Path) -> None:
    clear_spec_cache()
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (tmp_path / "a" / "spec.yaml").write_text(
        _SPEC_TEMPLATE.format(cid="dup_id", name="One"), encoding="utf-8"
    )
    (tmp_path / "b" / "spec.yaml").write_text(
        _SPEC_TEMPLATE.format(cid="dup_id", name="Two"), encoding="utf-8"
    )
    with pytest.raises(DuplicateConnectorError):
        load_all_specs(tmp_path)


def test_collision_with_existing_builtin_id_fails(tmp_path: Path) -> None:
    clear_spec_cache()
    (tmp_path / "github").mkdir()
    (tmp_path / "github" / "spec.yaml").write_text(
        _SPEC_TEMPLATE.format(cid="github", name="GitHub"), encoding="utf-8"
    )
    with pytest.raises(DuplicateConnectorError):
        load_all_specs(tmp_path, existing_ids={"github", "slack"})
