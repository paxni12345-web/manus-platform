"""Deterministic record-and-replay harness for LLM and tool eval calls.

Callers: evals/lab/cassette_store.py, evals runner, unit tests.
Constraints: Zero network calls during replay; deterministic ordering.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ReplayMismatchError(RuntimeError):
    """Raised when replay receives an unexpected or exhausted interaction."""


class RecordedInteraction(BaseModel):
    """Single recorded LLM or tool invocation."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["llm", "tool"]
    name: str
    request: dict[str, Any] = Field(default_factory=dict)
    response: dict[str, Any] = Field(default_factory=dict)
    latency_ms: float = 0.0
    cost_usd: float = 0.0


class EvalCassette(BaseModel):
    """Portable cassette capturing all interactions for one eval task run."""

    cassette_id: str
    task_id: str
    model: str
    prompt_version: str = "v1"
    interactions: list[RecordedInteraction] = Field(default_factory=list)


def _request_digest(kind: str, name: str, request: dict[str, Any]) -> str:
    canonical = json.dumps(
        {"kind": kind, "name": name, "request": request},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class CassetteRecorder:
    """Records ordered LLM/tool interactions into an EvalCassette."""

    def __init__(
        self,
        *,
        cassette_id: str,
        task_id: str,
        model: str,
        prompt_version: str = "v1",
    ) -> None:
        self._cassette_id = cassette_id
        self._task_id = task_id
        self._model = model
        self._prompt_version = prompt_version
        self._interactions: list[RecordedInteraction] = []

    def record(
        self,
        kind: Literal["llm", "tool"],
        name: str,
        request: dict[str, Any],
        response: dict[str, Any],
        *,
        latency_ms: float = 0.0,
        cost_usd: float = 0.0,
    ) -> RecordedInteraction:
        """Append one interaction and return it."""
        item = RecordedInteraction(
            kind=kind,
            name=name,
            request=dict(request),
            response=dict(response),
            latency_ms=latency_ms,
            cost_usd=cost_usd,
        )
        self._interactions.append(item)
        return item

    def build(self) -> EvalCassette:
        """Finalize and return an EvalCassette snapshot."""
        return EvalCassette(
            cassette_id=self._cassette_id,
            task_id=self._task_id,
            model=self._model,
            prompt_version=self._prompt_version,
            interactions=list(self._interactions),
        )


class CassetteReplayer:
    """Replays an EvalCassette deterministically without hitting live APIs."""

    def __init__(self, cassette: EvalCassette, *, strict: bool = True) -> None:
        self._cassette = cassette
        self._strict = strict
        self._cursor = 0
        self._by_digest: dict[str, list[RecordedInteraction]] = {}
        for item in cassette.interactions:
            digest = _request_digest(item.kind, item.name, item.request)
            self._by_digest.setdefault(digest, []).append(item)

    @property
    def remaining(self) -> int:
        """Number of unconsumed sequential interactions."""
        return max(0, len(self._cassette.interactions) - self._cursor)

    def replay(
        self,
        kind: Literal["llm", "tool"],
        name: str,
        request: dict[str, Any],
    ) -> dict[str, Any]:
        """Return deterministic recorded response for the matching call."""
        digest = _request_digest(kind, name, request)
        if self._strict:
            if self._cursor >= len(self._cassette.interactions):
                raise ReplayMismatchError(
                    f"Cassette {self._cassette.cassette_id!r} exhausted: {kind}:{name}"
                )
            expected = self._cassette.interactions[self._cursor]
            expected_digest = _request_digest(
                expected.kind, expected.name, expected.request
            )
            if digest != expected_digest:
                raise ReplayMismatchError(
                    f"Mismatch at step {self._cursor}: "
                    f"expected {expected.kind}:{expected.name}, got {kind}:{name}"
                )
            self._cursor += 1
            return dict(expected.response)

        bucket = self._by_digest.get(digest)
        if not bucket:
            raise ReplayMismatchError(f"No recorded interaction matching {kind}:{name}")
        return dict(bucket.pop(0).response)


__all__ = [
    "CassetteRecorder",
    "CassetteReplayer",
    "EvalCassette",
    "RecordedInteraction",
    "ReplayMismatchError",
]
