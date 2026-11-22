"""Taint-flow policy evaluation mapping (taint_label, sink) -> PolicyDecision."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from packages.contracts.security_ext2 import (
    PolicyAction,
    PolicyDecision,
    TaintLabel,
    TaintSource,
)
from packages.security.ext2.taint.explain import explain_taint_decision
from packages.security.ext2.taint.labels import has_secret, is_untrusted, join_labels
from packages.security.ext2.taint.propagation import propagate_tool_args
from packages.security.ext2.taint.sinks import SinkCategory, classify_sink

_EXTERNAL_EXFIL_SINKS = frozenset(
    {
        SinkCategory.email,
        SinkCategory.post,
        SinkCategory.share,
        SinkCategory.network_call,
    }
)


def evaluate_taint_policy(
    tool_name: str,
    arg_labels: Mapping[str, TaintLabel],
    args: Mapping[str, Any] | None = None,
) -> PolicyDecision:
    """Evaluate whether tainted arguments may flow into the target tool sink."""
    joined = (
        propagate_tool_args(args, arg_labels)
        if args is not None
        else join_labels(*arg_labels.values())
    )
    sink = classify_sink(tool_name, args)
    sorted_sources = sorted(joined.sources, key=lambda s: s.value)

    if has_secret(joined) and (sink is None or sink.category in _EXTERNAL_EXFIL_SINKS):
        action = PolicyAction.deny
        reason = f"Secret-tainted data cannot flow into '{tool_name}'."
        return PolicyDecision(
            action=action,
            matched_rules=["taint:secret_egress_deny"],
            reason=reason,
            explanation_user=explain_taint_decision(tool_name, action, joined),
            taint_sources=sorted_sources,
        )

    if sink is None:
        action = PolicyAction.allow
        return PolicyDecision(
            action=action,
            matched_rules=["taint:low_risk_allow"],
            reason=f"Tool '{tool_name}' is low risk and not a restricted sink.",
            explanation_user=explain_taint_decision(tool_name, action, joined),
            taint_sources=sorted_sources,
        )

    if has_secret(joined):
        action = PolicyAction.deny
        return PolicyDecision(
            action=action,
            matched_rules=["taint:secret_sink_deny"],
            reason=f"Secret-tainted data blocked at sink '{tool_name}'.",
            explanation_user=explain_taint_decision(tool_name, action, joined),
            taint_sources=sorted_sources,
        )

    if is_untrusted(joined):
        action = PolicyAction.ask
        return PolicyDecision(
            action=action,
            matched_rules=[f"taint:untrusted_to_{sink.category.value}_ask"],
            reason=(
                f"Untrusted taint ({', '.join(s.value for s in sorted_sources)}) "
                f"requires approval for {sink.risk.value}-risk sink '{tool_name}'."
            ),
            explanation_user=explain_taint_decision(tool_name, action, joined),
            taint_sources=sorted_sources,
        )

    if TaintSource.memory in joined.sources and not joined.declassified:
        action = PolicyAction.ask
        return PolicyDecision(
            action=action,
            matched_rules=[f"taint:memory_to_{sink.category.value}_ask"],
            reason=(
                f"Memory-derived arguments require confirmation for sink '{tool_name}'."
            ),
            explanation_user=explain_taint_decision(tool_name, action, joined),
            taint_sources=sorted_sources,
        )

    action = PolicyAction.allow
    rule = "taint:declassified_allow" if joined.declassified else "taint:trusted_allow"
    return PolicyDecision(
        action=action,
        matched_rules=[rule],
        reason=f"Arguments for '{tool_name}' satisfy taint policy.",
        explanation_user=explain_taint_decision(tool_name, action, joined),
        taint_sources=sorted_sources,
    )
