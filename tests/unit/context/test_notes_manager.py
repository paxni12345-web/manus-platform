"""Unit tests for packages/context/notes_manager.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.context.notes_manager import NotesManager
from packages.contracts.errors import AppError, ErrorCode


def test_upsert_section_overwrites_without_duplicating(tmp_workspace: Path) -> None:
    """Updating the same `## section` multiple times keeps exactly one heading."""
    mgr = NotesManager(tmp_workspace)
    mgr.upsert_section("Findings", "First draft")
    mgr.upsert_section("Next Steps", "Run pytest")
    mgr.upsert_section("findings", "Second refined draft")

    raw = mgr.read_notes()
    assert raw.lower().count("## findings") == 1
    assert "First draft" not in raw
    assert "Second refined draft" in raw
    assert mgr.get_section("Next Steps") == "Run pytest"
    assert list(mgr.read_sections().keys()) == ["findings", "Next Steps"]

    assert mgr.delete_section("FINDINGS") is True
    assert mgr.get_section("findings") is None
    assert mgr.delete_section("missing") is False


def test_findings_crud_and_context_selection(tmp_workspace: Path) -> None:
    """Findings write/overwrite cleanly and `select_for_context` respects bounds."""
    mgr = NotesManager(tmp_workspace)
    mgr.upsert_section("Database", "Postgres 16 uses RLS tenant_id policies")
    mgr.save_finding("db-pool", "Pooling tuning notes for Postgres", title="DB Pool")
    mgr.save_finding("db-pool", "Updated pool size = 20", title="DB Pool")
    mgr.save_finding("frontend-css", "Tailwind spacing scale", title="Frontend CSS")

    assert mgr.list_findings() == ["db-pool", "frontend-css"]
    assert "Updated pool size = 20" in mgr.read_finding("db-pool")
    assert "Pooling tuning" not in mgr.read_finding("db-pool")

    selected = mgr.select_for_context("postgres rls pool", max_items=2, max_chars=2000)
    assert len(selected) >= 1
    assert all(e.title != "frontend-css" for e in selected)
    formatted = NotesManager.format_entries(selected)
    assert formatted and formatted[0].startswith("### ")


def test_notes_manager_blocks_path_traversal(tmp_workspace: Path) -> None:
    """Escaping paths are blocked cleanly via AppError(PATH_TRAVERSAL)."""
    with pytest.raises(AppError) as exc_info:
        NotesManager(tmp_workspace, notes_filename="../escape.md")
    assert exc_info.value.code == ErrorCode.PATH_TRAVERSAL
