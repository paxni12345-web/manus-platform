"""Unit tests for packages.agent_core.multi.conflict_resolver."""

from __future__ import annotations

import pytest

from packages.agent_core.multi.conflict_resolver import (
    ConflictResolver,
    UnresolvedFileConflictError,
)


def test_overlapping_edits_never_silently_overwrite() -> None:
    """Overlapping changes raise without a reviewer and delegate when provided."""
    base = "line1\nline2\nline3"
    ours = "line1_a\nline2\nline3"
    theirs = "line1_b\nline2\nline3"

    with pytest.raises(UnresolvedFileConflictError):
        ConflictResolver.resolve_three_way(
            path="a.py", base=base, ours=ours, theirs=theirs
        )

    outcome = ConflictResolver.resolve_three_way(
        path="a.py",
        base=base,
        ours=ours,
        theirs=theirs,
        reviewer=lambda _p, _b, o, _t: o,
    )
    assert outcome.had_conflict is True
    assert outcome.resolved_by == "reviewer"
    assert outcome.merged_content == ours


def test_non_overlapping_edits_merge_cleanly() -> None:
    """Disjoint line edits across two agents merge via 3-way merge."""
    outcome = ConflictResolver.resolve_three_way(
        path="a.py",
        base="a\nb\nc",
        ours="a_1\nb\nc",
        theirs="a\nb\nc_2",
    )
    assert outcome.had_conflict is False
    assert outcome.merged_content == "a_1\nb\nc_2"
