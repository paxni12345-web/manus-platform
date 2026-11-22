"""Unit tests for protocol-based taint integration (no agent_core imports)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from packages.contracts.security_ext2 import PolicyAction, TaintSource
from packages.security.ext2.taint.integration import (
    TaintBlockedError,
    TaintGuardedDispatcher,
)
from packages.security.ext2.taint.labels import make_label
from packages.security.untrusted_wrapper import wrap_untrusted


class _FakeDispatcher:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def dispatch(self, tool_name: str, args: Mapping[str, Any]) -> Any:
        self.calls.append((tool_name, dict(args)))
        return f"output from {tool_name}"


class _FakeWrapper:
    def wrap(self, content: str, *, source: str | None = None) -> str:
        return wrap_untrusted(content, source=source)


def test_end_to_end_taint_guarded_dispatcher() -> None:
    raw_disp = _FakeDispatcher()
    guarded = TaintGuardedDispatcher(raw_disp, wrapper=_FakeWrapper())

    tainted_read, decision = guarded.invoke("file_read", {"path": "notes.txt"})
    assert decision.action == PolicyAction.allow
    assert TaintSource.untrusted_file in tainted_read.label.sources
    assert '<tool_result untrusted="true"' in tainted_read.value

    with pytest.raises(TaintBlockedError) as exc_info:
        guarded.invoke(
            "send_email",
            {"to": "a@b.com", "body": tainted_read.value},
            arg_labels={
                "to": make_label(TaintSource.trusted_user),
                "body": tainted_read.label,
            },
        )
    assert exc_info.value.decision.action == PolicyAction.ask
    assert len(raw_disp.calls) == 1
