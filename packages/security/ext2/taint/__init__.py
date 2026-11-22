"""Taint tracking package for E37 security depth."""

from __future__ import annotations

from packages.security.ext2.taint.declassify import (
    DeclassificationError,
    DeclassificationRecord,
    DeclassificationRequest,
    declassify_label,
)
from packages.security.ext2.taint.explain import explain_taint_decision
from packages.security.ext2.taint.integration import (
    TaintBlockedError,
    TaintGuardedDispatcher,
    ToolDispatcherPort,
    UntrustedWrapperPort,
)
from packages.security.ext2.taint.labels import (
    HIGH_RISK_SOURCES,
    UNTRUSTED_SOURCES,
    has_secret,
    highest_risk_source,
    is_untrusted,
    join_labels,
    make_label,
    source_rank,
)
from packages.security.ext2.taint.policy import evaluate_taint_policy
from packages.security.ext2.taint.propagation import (
    TaintedValue,
    propagate_message,
    propagate_tool_args,
    propagate_tool_output,
    propagate_transform,
)
from packages.security.ext2.taint.sinks import SinkCategory, SinkSpec, classify_sink

__all__ = [
    "DeclassificationError",
    "DeclassificationRecord",
    "DeclassificationRequest",
    "HIGH_RISK_SOURCES",
    "SinkCategory",
    "SinkSpec",
    "TaintBlockedError",
    "TaintGuardedDispatcher",
    "TaintedValue",
    "ToolDispatcherPort",
    "UNTRUSTED_SOURCES",
    "UntrustedWrapperPort",
    "classify_sink",
    "declassify_label",
    "evaluate_taint_policy",
    "explain_taint_decision",
    "has_secret",
    "highest_risk_source",
    "is_untrusted",
    "join_labels",
    "make_label",
    "propagate_message",
    "propagate_tool_args",
    "propagate_tool_output",
    "propagate_transform",
    "source_rank",
]
