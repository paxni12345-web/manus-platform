"""Bounded parallel executor for read-only tool calls with strict write serialization.

Callers: Agent tool_dispatcher, step_runner, and unit tests.
Constraints: Strictly serializes mutating/shell/browser/same-file calls; <=250 LOC.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Protocol, runtime_checkable

from packages.agent_core.cancel_token import CancelToken
from packages.config.limits import MAX_READ_ONLY_PARALLEL_TOOLS
from packages.contracts.llm import ToolUseBlock
from packages.contracts.tool import ToolSpec

_SERIAL_PREFIXES: Final[tuple[str, ...]] = ("browser_", "shell_")
_ALWAYS_SERIAL: Final[frozenset[str]] = frozenset(
    "file_write file_edit python_exec expose_port deploy_site "
    "ask_user notify_user todo_update spawn_subagent finish".split()
)
_PATH_KEYS: Final = ("path", "file_path", "target", "target_path", "directory")


@runtime_checkable
class ToolSpecProvider(Protocol):
    """Minimal protocol satisfied by Tool objects exposing a ToolSpec."""

    def spec(self) -> ToolSpec: ...


ToolMeta = ToolSpec | ToolSpecProvider | Mapping[str, Any]
ToolResolver = Callable[[str], ToolMeta | None] | Mapping[str, ToolMeta]


@dataclass(frozen=True, slots=True)
class ExecutionWave:
    """Planned group of call indices executed either sequentially or concurrently."""

    indices: tuple[int, ...]
    parallel: bool
    tool_names: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ParallelExecutionResult[T]:
    """Ordered outcomes and execution telemetry for a dispatched tool call batch."""

    items: tuple[T, ...]
    waves: tuple[ExecutionWave, ...]
    parallel_batches: int
    parallelized_calls: int
    serialized_calls: int
    max_observed_concurrency: int


def _norm_path(raw: str) -> str:
    s = raw.strip().replace("\\", "/").lstrip("./")
    while "//" in s:
        s = s.replace("//", "/")
    return s.rstrip("/") or "."


def extract_target_paths(call: ToolUseBlock) -> frozenset[str]:
    """Extract normalized workspace path targets from a ToolUseBlock's arguments."""
    out: set[str] = set()
    for k in _PATH_KEYS:
        if isinstance((v := call.input.get(k)), str) and v.strip():
            out.add(_norm_path(v))
    if isinstance((multi := call.input.get("paths")), list | tuple | set):
        for item in multi:
            if isinstance(item, str) and item.strip():
                out.add(_norm_path(item))
    return frozenset(out)


def _lookup_meta(name: str, resolver: ToolResolver | None) -> ToolMeta | None:
    if resolver is None:
        return None
    return resolver.get(name) if isinstance(resolver, Mapping) else resolver(name)


def is_parallel_safe(call: ToolUseBlock, meta: ToolMeta | None) -> bool:
    """Return True iff call is strictly read-only and safe to execute concurrently."""
    name = call.name.strip()
    if not name or name.startswith(_SERIAL_PREFIXES) or name in _ALWAYS_SERIAL:
        return False
    if meta is None:
        return False
    if isinstance(meta, Mapping):
        ro, explicit = bool(meta.get("read_only", False)), meta.get("parallel_safe")
    elif isinstance(meta, ToolSpec):
        ro, explicit = meta.read_only, getattr(meta, "parallel_safe", None)
    else:
        sp = meta.spec()
        ro = sp.read_only
        explicit = getattr(meta, "parallel_safe", getattr(sp, "parallel_safe", None))
    return False if explicit is False else bool(ro)


def _flush(buf: list[tuple[int, ToolUseBlock]], waves: list[ExecutionWave]) -> None:
    if buf:
        idx = tuple(i for i, _ in buf)
        waves.append(
            ExecutionWave(
                indices=idx,
                parallel=len(idx) > 1,
                tool_names=tuple(c.name for _, c in buf),
            )
        )
        buf.clear()


def plan_execution_waves(
    calls: Sequence[ToolUseBlock], resolver: ToolResolver | None = None
) -> tuple[ExecutionWave, ...]:
    """Partition calls into sequential barriers and consecutive parallel-safe waves."""
    waves: list[ExecutionWave] = []
    pending: list[tuple[int, ToolUseBlock]] = []
    for idx, call in enumerate(calls):
        if is_parallel_safe(call, _lookup_meta(call.name, resolver)):
            pending.append((idx, call))
            continue
        _flush(pending, waves)
        waves.append(
            ExecutionWave(indices=(idx,), parallel=False, tool_names=(call.name,))
        )
    _flush(pending, waves)
    return tuple(waves)


def has_path_conflict(calls: Iterable[ToolUseBlock]) -> bool:
    """Return True if two mutating/mixed calls touch an overlapping workspace path."""
    written: set[str] = set()
    seen: set[str] = set()
    for call in calls:
        targets = extract_target_paths(call)
        mutates = call.name in {"file_write", "file_edit"}
        if (targets & written) or (mutates and (targets & seen)):
            return True
        seen.update(targets)
        if mutates:
            written.update(targets)
    return False


class ParallelToolExecutor:
    """Executes tool batches with bounded read-only concurrency and strict barriers."""

    def __init__(
        self,
        *,
        resolver: ToolResolver | None = None,
        max_concurrency: int = MAX_READ_ONLY_PARALLEL_TOOLS,
    ) -> None:
        if max_concurrency < 1:
            raise ValueError("max_concurrency must be >= 1")
        self._resolver, self._max_concurrency = resolver, max_concurrency

    @property
    def max_concurrency(self) -> int:
        """Maximum simultaneous executions allowed in any parallel read-only wave."""
        return self._max_concurrency

    def plan(
        self, calls: Sequence[ToolUseBlock], *, resolver: ToolResolver | None = None
    ) -> tuple[ExecutionWave, ...]:
        """Build deterministic ExecutionWaves for calls without executing them."""
        return plan_execution_waves(calls, resolver or self._resolver)

    async def execute_batch[T](
        self,
        calls: Sequence[ToolUseBlock],
        executor: Callable[[ToolUseBlock], Awaitable[T]],
        *,
        resolver: ToolResolver | None = None,
        cancel_token: CancelToken | None = None,
    ) -> ParallelExecutionResult[T]:
        """Execute calls across planned waves and return results in original order."""
        if not calls:
            return ParallelExecutionResult((), (), 0, 0, 0, 0)
        waves = self.plan(calls, resolver=resolver)
        out: list[T | None] = [None] * len(calls)
        sem = asyncio.Semaphore(self._max_concurrency)
        active = max_seen = 0

        async def _run_one(idx: int) -> None:
            nonlocal active, max_seen
            async with sem:
                if cancel_token is not None:
                    cancel_token.raise_if_cancelled()
                active += 1
                max_seen = max(max_seen, active)
                try:
                    out[idx] = await executor(calls[idx])
                finally:
                    active -= 1

        for w in waves:
            if cancel_token is not None:
                cancel_token.raise_if_cancelled()
            if w.parallel:
                await asyncio.gather(*(_run_one(i) for i in w.indices))
            else:
                await _run_one(w.indices[0])

        par_b = sum(1 for w in waves if w.parallel)
        par_c = sum(len(w.indices) for w in waves if w.parallel)
        ordered = tuple(x for x in out if x is not None)
        return ParallelExecutionResult(
            ordered, waves, par_b, par_c, len(calls) - par_c, max_seen
        )


__all__ = (
    "ExecutionWave ParallelExecutionResult ParallelToolExecutor ToolResolver "
    "extract_target_paths has_path_conflict is_parallel_safe plan_execution_waves"
).split()
