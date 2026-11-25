"""Three-way file conflict resolver preventing silent overwrites."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


class UnresolvedFileConflictError(RuntimeError):
    """Raised when overlapping file edits cannot be merged without reviewer input."""


@dataclass(frozen=True, slots=True)
class FileMergeOutcome:
    """Result of resolving concurrent edits to the same file."""

    path: str
    merged_content: str
    had_conflict: bool
    resolved_by: str


class ConflictResolver:
    """Resolves multi-agent file edits using 3-way merge or reviewer arbitration."""

    @staticmethod
    def resolve_three_way(
        *,
        path: str,
        base: str,
        ours: str,
        theirs: str,
        reviewer: Callable[[str, str, str, str], str] | None = None,
    ) -> FileMergeOutcome:
        """Perform line-level 3-way merge; escalate overlapping edits to reviewer."""
        if ours == theirs:
            return FileMergeOutcome(
                path=path,
                merged_content=ours,
                had_conflict=False,
                resolved_by="identical",
            )
        if ours == base:
            return FileMergeOutcome(
                path=path,
                merged_content=theirs,
                had_conflict=False,
                resolved_by="fast_forward_theirs",
            )
        if theirs == base:
            return FileMergeOutcome(
                path=path,
                merged_content=ours,
                had_conflict=False,
                resolved_by="fast_forward_ours",
            )

        base_lines = base.splitlines()
        ours_lines = ours.splitlines()
        theirs_lines = theirs.splitlines()

        if len(base_lines) == len(ours_lines) == len(theirs_lines):
            merged_lines: list[str] = []
            overlapping = False
            for b_line, o_line, t_line in zip(
                base_lines, ours_lines, theirs_lines, strict=True
            ):
                if o_line == t_line:
                    merged_lines.append(o_line)
                elif o_line == b_line:
                    merged_lines.append(t_line)
                elif t_line == b_line:
                    merged_lines.append(o_line)
                else:
                    overlapping = True
                    break
            if not overlapping:
                return FileMergeOutcome(
                    path=path,
                    merged_content="\n".join(merged_lines),
                    had_conflict=False,
                    resolved_by="three_way_clean",
                )

        if reviewer is not None:
            decision = reviewer(path, base, ours, theirs)
            return FileMergeOutcome(
                path=path,
                merged_content=decision,
                had_conflict=True,
                resolved_by="reviewer",
            )

        raise UnresolvedFileConflictError(
            f"Overlapping edits to {path!r} require reviewer resolution."
        )


__all__ = ["ConflictResolver", "FileMergeOutcome", "UnresolvedFileConflictError"]
