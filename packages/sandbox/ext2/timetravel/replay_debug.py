"""Deterministic cassette-backed step replay for debugging failures."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class CassetteEntry:
    """Recorded LLM/tool invocation and deterministic output for one step."""

    step_seq: int
    tool_name: str
    args: dict[str, Any]
    recorded_output: Any
    recorded_error: str | None = None


@dataclass(frozen=True, slots=True)
class ReplayFailure:
    """First failure encountered during deterministic step replay."""

    step_seq: int
    tool_name: str
    error: str


@dataclass(frozen=True, slots=True)
class ReplayResult:
    """Outcome of replaying a range of steps against a cassette."""

    replayed_steps: tuple[int, ...]
    failure: ReplayFailure | None = None

    @property
    def succeeded(self) -> bool:
        return self.failure is None


StepExecutor = Callable[[CassetteEntry, dict[str, bytes]], Any]


def replay_range(
    cassette: list[CassetteEntry],
    *,
    start_step: int,
    end_step: int,
    initial_files: dict[str, bytes] | None = None,
    executor: StepExecutor | None = None,
) -> ReplayResult:
    """Replay steps in ``[start_step, end_step]`` until completion or failure."""
    workspace = dict(initial_files or {})
    selected = sorted(
        (c for c in cassette if start_step <= c.step_seq <= end_step),
        key=lambda c: c.step_seq,
    )
    replayed: list[int] = []

    for entry in selected:
        replayed.append(entry.step_seq)
        if entry.recorded_error is not None:
            return ReplayResult(
                replayed_steps=tuple(replayed),
                failure=ReplayFailure(
                    step_seq=entry.step_seq,
                    tool_name=entry.tool_name,
                    error=entry.recorded_error,
                ),
            )
        if executor is not None:
            try:
                executor(entry, workspace)
            except Exception as exc:
                return ReplayResult(
                    replayed_steps=tuple(replayed),
                    failure=ReplayFailure(
                        step_seq=entry.step_seq,
                        tool_name=entry.tool_name,
                        error=str(exc),
                    ),
                )
    return ReplayResult(replayed_steps=tuple(replayed), failure=None)
