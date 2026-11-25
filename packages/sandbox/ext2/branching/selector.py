"""Branch selector choosing the best verified branch or honoring user choice."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.sandbox_ext2 import BranchSpec, BranchState


class NoViableBranchError(ValueError):
    """Raised when no selectable branch exists."""


@dataclass(frozen=True, slots=True)
class BranchCandidate:
    """Evaluated branch candidate with verifier pass flag."""

    spec: BranchSpec
    verifier_passed: bool


def select_best_branch(
    candidates: list[BranchCandidate],
    *,
    preferred_branch_id: str | None = None,
) -> BranchCandidate:
    """Select the user-preferred branch or highest-scoring verified branch.

    A branch whose verifier failed is never chosen when at least one
    verifier-passing completed branch exists.
    """
    selectable = [
        c
        for c in candidates
        if c.spec.state in {BranchState.completed, BranchState.selected}
    ]
    if not selectable:
        raise NoViableBranchError("No completed branches available for selection")

    if preferred_branch_id is not None:
        for candidate in selectable:
            if candidate.spec.branch_id == preferred_branch_id:
                return candidate
        raise NoViableBranchError(
            f"Preferred branch {preferred_branch_id} is not selectable"
        )

    verified = [c for c in selectable if c.verifier_passed]
    pool = verified if verified else selectable
    return max(pool, key=lambda c: (c.spec.score, -float(c.spec.spent_usd)))
