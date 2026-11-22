"""Blind pairwise human-evaluation queue hiding model identities from raters.

Callers: Admin human-eval UI, CLI, unit tests.
Constraints: Pure Pydantic + stdlib; rater views never expose model names.
"""

from __future__ import annotations

import random
from typing import Literal

from pydantic import BaseModel, ConfigDict


class BlindPairView(BaseModel):
    """Sanitized pairwise comparison card shown to human raters."""

    model_config = ConfigDict(frozen=True)

    pair_id: str
    task_id: str
    prompt: str
    option_a: str
    option_b: str


class PairwiseVote(BaseModel):
    """Recorded blind human vote resolved back to underlying models."""

    pair_id: str
    rater_id: str
    choice: Literal["A", "B", "tie"]
    winner_model: str | None = None


class _InternalPair(BaseModel):
    pair_id: str
    task_id: str
    prompt: str
    option_a: str
    option_b: str
    model_a: str
    model_b: str


class HumanEvalQueue:
    """Manages blind A/B pairs with seeded side randomization."""

    def __init__(self, *, seed: int = 42) -> None:
        self._rng = random.Random(seed)  # noqa: S311
        self._pairs: dict[str, _InternalPair] = {}
        self._votes: list[PairwiseVote] = []

    def enqueue(
        self,
        *,
        pair_id: str,
        task_id: str,
        prompt: str,
        model_left: str,
        response_left: str,
        model_right: str,
        response_right: str,
    ) -> BlindPairView:
        """Add a model pair with randomized A/B assignment."""
        swap = self._rng.random() < 0.5
        if swap:
            opt_a, mod_a = response_right, model_right
            opt_b, mod_b = response_left, model_left
        else:
            opt_a, mod_a = response_left, model_left
            opt_b, mod_b = response_right, model_right

        internal = _InternalPair(
            pair_id=pair_id,
            task_id=task_id,
            prompt=prompt,
            option_a=opt_a,
            option_b=opt_b,
            model_a=mod_a,
            model_b=mod_b,
        )
        self._pairs[pair_id] = internal
        return BlindPairView(
            pair_id=pair_id,
            task_id=task_id,
            prompt=prompt,
            option_a=opt_a,
            option_b=opt_b,
        )

    def get_blind_view(self, pair_id: str) -> BlindPairView:
        """Return rater-safe view containing no model identifiers."""
        p = self._pairs[pair_id]
        return BlindPairView(
            pair_id=p.pair_id,
            task_id=p.task_id,
            prompt=p.prompt,
            option_a=p.option_a,
            option_b=p.option_b,
        )

    def submit_vote(
        self, pair_id: str, rater_id: str, choice: Literal["A", "B", "tie"]
    ) -> PairwiseVote:
        """Record a rater vote and resolve the winning model internally."""
        pair = self._pairs[pair_id]
        winner: str | None = None
        if choice == "A":
            winner = pair.model_a
        elif choice == "B":
            winner = pair.model_b
        vote = PairwiseVote(
            pair_id=pair_id,
            rater_id=rater_id,
            choice=choice,
            winner_model=winner,
        )
        self._votes.append(vote)
        return vote

    def tally(self) -> dict[str, int]:
        """Return win counts per model across all recorded votes."""
        counts: dict[str, int] = {}
        for vote in self._votes:
            if vote.winner_model is not None:
                counts[vote.winner_model] = counts.get(vote.winner_model, 0) + 1
        return counts


__all__ = ["BlindPairView", "HumanEvalQueue", "PairwiseVote"]
