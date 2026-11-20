"""Detects repetitive tool loops (identical >=3 and alternating A-B-A-B patterns).

Callers: Agent loop, step_runner, reflector, and unit tests.
Constraints: Triggers replan/ask_user on loops; zero false positives on normal work.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.step import Step

DEFAULT_IDENTICAL_THRESHOLD: Final[int] = 3
DEFAULT_ALTERNATING_CYCLES: Final[int] = 2


class LoopPattern(StrEnum):
    """Kind of repetitive tool invocation loop detected."""

    none = "none"
    identical_repeat = "identical_repeat"
    alternating_abab = "alternating_abab"


class LoopResolutionAction(StrEnum):
    """Corrective action required when a tool loop is detected."""

    none = "none"
    replan = "replan"
    ask_user = "ask_user"


class ToolCallSignature(BaseModel):
    """Canonical fingerprint of a single tool invocation (tool name + sorted args)."""

    model_config = ConfigDict(frozen=True)

    tool: str
    args_json: str
    args_hash: str

    @property
    def key(self) -> tuple[str, str]:
        """Return (tool, args_hash) identity tuple."""
        return (self.tool, self.args_hash)


class LoopDetectionResult(BaseModel):
    """Outcome of checking recent tool call history for execution loops."""

    model_config = ConfigDict(frozen=True)

    detected: bool = False
    pattern: LoopPattern = LoopPattern.none
    action: LoopResolutionAction = LoopResolutionAction.none
    repeat_count: int = Field(default=0, ge=0)
    involved_tools: tuple[str, ...] = ()
    guidance: str = ""


def make_call_signature(
    tool: str, args: Mapping[str, Any] | None = None
) -> ToolCallSignature:
    """Build a deterministic ToolCallSignature from tool name and arguments."""
    normalized = json.dumps(
        dict(args or {}), sort_keys=True, separators=(",", ":"), default=str
    )
    digest = hashlib.sha256(f"{tool}:{normalized}".encode()).hexdigest()[:16]
    return ToolCallSignature(tool=tool, args_json=normalized, args_hash=digest)


def _coerce_signature(entry: Any) -> ToolCallSignature:
    if isinstance(entry, ToolCallSignature):
        return entry
    if isinstance(entry, Step):
        return make_call_signature(entry.tool, entry.args)
    if isinstance(entry, tuple):
        return make_call_signature(str(entry[0]), entry[1])
    if isinstance(entry, Mapping):
        raw_args = entry.get("args")
        return make_call_signature(
            str(entry.get("tool", "")),
            raw_args if isinstance(raw_args, Mapping) else None,
        )
    raise TypeError(f"Unsupported loop step entry: {type(entry).__name__}")


def detect_loop_in_signatures(
    signatures: Sequence[ToolCallSignature],
    *,
    identical_threshold: int = DEFAULT_IDENTICAL_THRESHOLD,
    alternating_cycles: int = DEFAULT_ALTERNATING_CYCLES,
    prior_detections: int = 0,
) -> LoopDetectionResult:
    """Inspect ordered ToolCallSignatures for identical (>=3) or A-B-A-B loops."""
    if identical_threshold < 2 or alternating_cycles < 2:
        raise ValueError("identical_threshold and alternating_cycles must be >= 2")
    n = len(signatures)
    if n < identical_threshold:
        return LoopDetectionResult()

    last_sig = signatures[-1]
    streak = 0
    for sig in reversed(signatures):
        if sig.key == last_sig.key:
            streak += 1
        else:
            break

    action = (
        LoopResolutionAction.ask_user
        if prior_detections >= 1
        else LoopResolutionAction.replan
    )

    if streak >= identical_threshold:
        guidance = (
            f"Loop detected: tool {last_sig.tool!r} called {streak} times in a row "
            f"with identical args ({last_sig.args_json}). "
            f"Action: {action.value} (update plan via todo_update or call ask_user)."
        )
        return LoopDetectionResult(
            detected=True,
            pattern=LoopPattern.identical_repeat,
            action=action,
            repeat_count=streak,
            involved_tools=(last_sig.tool,),
            guidance=guidance,
        )

    window_len = alternating_cycles * 2
    if n >= window_len:
        tail = signatures[-window_len:]
        first, second = tail[0], tail[1]
        if first.key != second.key:
            exact_abab = all(
                tail[i].key == (first.key if i % 2 == 0 else second.key)
                for i in range(window_len)
            )
            if exact_abab:
                guidance = (
                    f"Alternating A-B-A-B loop between {first.tool!r} and "
                    f"{second.tool!r} across {window_len} steps. "
                    f"Action: {action.value} (replan or ask_user)."
                )
                return LoopDetectionResult(
                    detected=True,
                    pattern=LoopPattern.alternating_abab,
                    action=action,
                    repeat_count=window_len,
                    involved_tools=(first.tool, second.tool),
                    guidance=guidance,
                )

    return LoopDetectionResult()


class LoopDetector:
    """Stateful detector tracking tool call signatures across an agent task run."""

    def __init__(
        self,
        *,
        identical_threshold: int = DEFAULT_IDENTICAL_THRESHOLD,
        alternating_cycles: int = DEFAULT_ALTERNATING_CYCLES,
    ) -> None:
        self._identical_threshold = identical_threshold
        self._alternating_cycles = alternating_cycles
        self._history: list[ToolCallSignature] = []
        self._detection_count = 0

    @property
    def history(self) -> tuple[ToolCallSignature, ...]:
        return tuple(self._history)

    @property
    def detection_count(self) -> int:
        return self._detection_count

    def reset(self) -> None:
        """Clear recorded call signatures and loop detection counter."""
        self._history.clear()
        self._detection_count = 0

    def record(
        self, tool: str, args: Mapping[str, Any] | None = None
    ) -> LoopDetectionResult:
        """Record a tool invocation and return LoopDetectionResult."""
        self._history.append(make_call_signature(tool, args))
        result = detect_loop_in_signatures(
            self._history,
            identical_threshold=self._identical_threshold,
            alternating_cycles=self._alternating_cycles,
            prior_detections=self._detection_count,
        )
        if result.detected:
            self._detection_count += 1
        return result

    def check_steps(self, steps: Sequence[Any]) -> LoopDetectionResult:
        """Evaluate an arbitrary sequence of steps/calls without mutating history."""
        sigs = [_coerce_signature(s) for s in steps]
        return detect_loop_in_signatures(
            sigs,
            identical_threshold=self._identical_threshold,
            alternating_cycles=self._alternating_cycles,
            prior_detections=self._detection_count,
        )


__all__ = [
    "DEFAULT_ALTERNATING_CYCLES",
    "DEFAULT_IDENTICAL_THRESHOLD",
    "LoopDetectionResult",
    "LoopDetector",
    "LoopPattern",
    "LoopResolutionAction",
    "ToolCallSignature",
    "detect_loop_in_signatures",
    "make_call_signature",
]
