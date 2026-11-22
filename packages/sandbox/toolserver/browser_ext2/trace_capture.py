"""Browser execution trace capture and deterministic replay.

Callers: browser_ext2 core loop, debugging/eval harness.
Constraints: ADR-003 compliant.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class TraceStep:
    """Single recorded step in a browser session trace."""

    step_index: int
    action: str
    target: str
    value: str = ""
    url: str = ""
    dom_digest: str = ""
    dom_summary: str = ""
    thumbnail_b64: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ReplayReport:
    """Outcome of replaying a recorded trace."""

    total_steps: int
    replayed_steps: int
    matched: bool
    mismatched_step: int | None = None


class TraceRecorder:
    """Records compact browser steps for JSON persistence and deterministic replay."""

    def __init__(self, trace_id: str) -> None:
        self.trace_id = trace_id
        self._steps: list[TraceStep] = []

    def record(
        self,
        *,
        action: str,
        target: str,
        value: str = "",
        url: str = "",
        html: str = "",
        thumbnail_b64: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> TraceStep:
        """Append a step with compact DOM digest and summary."""
        digest = hashlib.sha256(html.encode("utf-8")).hexdigest()[:16] if html else ""
        summary = " ".join(html.split())[:240]
        step = TraceStep(
            step_index=len(self._steps),
            action=action,
            target=target,
            value=value,
            url=url,
            dom_digest=digest,
            dom_summary=summary,
            thumbnail_b64=thumbnail_b64,
            metadata=dict(metadata or {}),
        )
        self._steps.append(step)
        return step

    @property
    def steps(self) -> tuple[TraceStep, ...]:
        """Return all recorded steps."""
        return tuple(self._steps)

    def to_json(self) -> str:
        """Serialize the trace to JSON."""
        return json.dumps(
            {"trace_id": self.trace_id, "steps": [asdict(s) for s in self._steps]},
            ensure_ascii=False,
        )

    @classmethod
    def from_json(cls, payload: str) -> TraceRecorder:
        """Deserialize a trace from JSON."""
        data = json.loads(payload)
        rec = cls(trace_id=str(data["trace_id"]))
        for item in data.get("steps", []):
            rec._steps.append(TraceStep(**item))
        return rec

    def replay(
        self,
        executor: Callable[[TraceStep], str],
    ) -> ReplayReport:
        """Replay each step via executor(step) -> resulting_html and verify digests."""
        for step in self._steps:
            actual_html = executor(step)
            actual_digest = (
                hashlib.sha256(actual_html.encode("utf-8")).hexdigest()[:16]
                if actual_html
                else ""
            )
            if step.dom_digest and actual_digest != step.dom_digest:
                return ReplayReport(
                    total_steps=len(self._steps),
                    replayed_steps=step.step_index + 1,
                    matched=False,
                    mismatched_step=step.step_index,
                )
        return ReplayReport(
            total_steps=len(self._steps),
            replayed_steps=len(self._steps),
            matched=True,
        )
