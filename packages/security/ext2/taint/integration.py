"""Protocol-based taint integration for tool dispatchers and untrusted wrappers.

Never imports packages.agent_core; callers inject concrete implementations.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol, runtime_checkable

from packages.contracts.security_ext2 import PolicyAction, PolicyDecision, TaintLabel
from packages.security.ext2.taint.policy import evaluate_taint_policy
from packages.security.ext2.taint.propagation import TaintedValue, propagate_tool_output


@runtime_checkable
class ToolDispatcherPort(Protocol):
    """Minimal protocol for executing a tool call."""

    def dispatch(self, tool_name: str, args: Mapping[str, Any]) -> Any:
        """Execute tool_name with args and return the raw tool output."""
        ...


@runtime_checkable
class UntrustedWrapperPort(Protocol):
    """Minimal protocol for wrapping untrusted tool outputs."""

    def wrap(self, content: str, *, source: str | None = None) -> str:
        """Wrap untrusted content safely."""
        ...


class TaintBlockedError(PermissionError):
    """Raised when taint policy denies or requires approval for a tool invocation."""

    def __init__(self, decision: PolicyDecision) -> None:
        self.decision = decision
        super().__init__(decision.explanation_user or decision.reason)


class TaintGuardedDispatcher:
    """Wraps a ToolDispatcherPort to enforce taint policy on inputs and outputs."""

    def __init__(
        self,
        dispatcher: ToolDispatcherPort,
        wrapper: UntrustedWrapperPort | None = None,
    ) -> None:
        self._dispatcher = dispatcher
        self._wrapper = wrapper

    def invoke(
        self,
        tool_name: str,
        args: Mapping[str, Any],
        arg_labels: Mapping[str, TaintLabel] | None = None,
    ) -> tuple[TaintedValue, PolicyDecision]:
        """Evaluate taint policy, execute if allowed, and return tainted output."""
        labels = arg_labels or {}
        decision = evaluate_taint_policy(tool_name, labels, args)
        if decision.action in (PolicyAction.deny, PolicyAction.ask):
            raise TaintBlockedError(decision)

        raw_output = self._dispatcher.dispatch(tool_name, args)
        if self._wrapper is not None and isinstance(raw_output, str):
            raw_output = self._wrapper.wrap(raw_output, source=tool_name)

        tainted_out = propagate_tool_output(tool_name, raw_output)
        return tainted_out, decision
