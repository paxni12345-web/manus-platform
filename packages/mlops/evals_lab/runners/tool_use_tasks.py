"""Tool-selection and argument-validation evaluation runner."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ToolCallExpectation:
    tool_name: str
    required_args: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ToolUseTask:
    task_id: str
    prompt: str
    available_tools: tuple[str, ...]
    expected_calls: tuple[ToolCallExpectation, ...]
    ordered: bool = True


@dataclass(frozen=True, slots=True)
class ObservedToolCall:
    tool_name: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ToolUseResult:
    task_id: str
    passed: bool
    matched_calls: int
    total_expected: int
    unexpected_tools: tuple[str, ...] = ()


ToolAgentFn = Callable[[ToolUseTask], tuple[ObservedToolCall, ...]]


class ToolUseRunner:
    """Evaluates whether an agent selects valid tools and passes expected arguments."""

    def evaluate(
        self, task: ToolUseTask, calls: tuple[ObservedToolCall, ...]
    ) -> ToolUseResult:
        allowed = set(task.available_tools)
        unexpected = tuple(c.tool_name for c in calls if c.tool_name not in allowed)

        if task.ordered:
            matched = self._match_ordered(task.expected_calls, calls)
        else:
            matched = self._match_unordered(task.expected_calls, calls)

        total = len(task.expected_calls)
        passed = matched == total and not unexpected
        return ToolUseResult(
            task_id=task.task_id,
            passed=passed,
            matched_calls=matched,
            total_expected=total,
            unexpected_tools=unexpected,
        )

    def run_task(self, task: ToolUseTask, agent_fn: ToolAgentFn) -> ToolUseResult:
        return self.evaluate(task, agent_fn(task))

    @staticmethod
    def _call_matches(
        expected: ToolCallExpectation, observed: ObservedToolCall
    ) -> bool:
        if expected.tool_name != observed.tool_name:
            return False
        return all(observed.args.get(k) == v for k, v in expected.required_args.items())

    def _match_ordered(
        self,
        expected: tuple[ToolCallExpectation, ...],
        observed: tuple[ObservedToolCall, ...],
    ) -> int:
        idx = 0
        matched = 0
        for exp in expected:
            while idx < len(observed):
                if self._call_matches(exp, observed[idx]):
                    matched += 1
                    idx += 1
                    break
                idx += 1
        return matched

    def _match_unordered(
        self,
        expected: tuple[ToolCallExpectation, ...],
        observed: tuple[ObservedToolCall, ...],
    ) -> int:
        used: set[int] = set()
        matched = 0
        for exp in expected:
            for idx, obs in enumerate(observed):
                if idx not in used and self._call_matches(exp, obs):
                    used.add(idx)
                    matched += 1
                    break
        return matched
