"""Sink classification for tools with medium or high risk."""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from typing import Any, Final

from pydantic import BaseModel, ConfigDict

from packages.contracts.tool import RiskLevel
from packages.security.risk_classifier import classify_action_risk


class SinkCategory(StrEnum):
    """Canonical sink categories for taint enforcement."""

    email = "email"
    post = "post"
    share = "share"
    payment = "payment"
    delete = "delete"
    code_exec = "code_exec"
    network_call = "network_call"
    memory_write = "memory_write"
    other_medium_plus = "other_medium_plus"


class SinkSpec(BaseModel):
    """Descriptor for a taint-sensitive sink tool."""

    model_config = ConfigDict(frozen=True)

    tool_name: str
    category: SinkCategory
    risk: RiskLevel
    sensitive_args: tuple[str, ...] = ()


_EXPLICIT_SINKS: Final[dict[str, tuple[SinkCategory, RiskLevel, tuple[str, ...]]]] = {
    "send_email": (
        SinkCategory.email,
        RiskLevel.high,
        ("to", "cc", "bcc", "body", "subject"),
    ),
    "email_send": (SinkCategory.email, RiskLevel.high, ("to", "body", "subject")),
    "post_message": (SinkCategory.post, RiskLevel.high, ("channel", "text", "body")),
    "slack_post": (SinkCategory.post, RiskLevel.high, ("channel", "text")),
    "line_send": (SinkCategory.post, RiskLevel.high, ("to", "message", "text")),
    "share_file": (
        SinkCategory.share,
        RiskLevel.high,
        ("recipient", "email", "file_id"),
    ),
    "create_payment": (
        SinkCategory.payment,
        RiskLevel.high,
        ("amount", "recipient", "currency"),
    ),
    "transfer_funds": (SinkCategory.payment, RiskLevel.high, ("amount", "to_account")),
    "delete_file": (SinkCategory.delete, RiskLevel.medium, ("path",)),
    "bulk_delete": (SinkCategory.delete, RiskLevel.high, ("paths", "pattern")),
    "sandbox_exec": (SinkCategory.code_exec, RiskLevel.medium, ("command", "code")),
    "bash": (SinkCategory.code_exec, RiskLevel.medium, ("command",)),
    "python_exec": (SinkCategory.code_exec, RiskLevel.medium, ("code",)),
    "http_request": (
        SinkCategory.network_call,
        RiskLevel.medium,
        ("url", "body", "headers"),
    ),
    "web_fetch": (SinkCategory.network_call, RiskLevel.medium, ("url",)),
    "memory_write": (SinkCategory.memory_write, RiskLevel.medium, ("content", "key")),
    "save_memory": (SinkCategory.memory_write, RiskLevel.medium, ("content", "key")),
}


def _infer_category(tool_name: str) -> SinkCategory:
    lower = tool_name.lower()
    if "email" in lower:
        return SinkCategory.email
    if "post" in lower or "send" in lower or "message" in lower:
        return SinkCategory.post
    if "share" in lower:
        return SinkCategory.share
    if "pay" in lower or "transfer" in lower or "charge" in lower:
        return SinkCategory.payment
    if "delete" in lower or "remove" in lower:
        return SinkCategory.delete
    if "exec" in lower or "bash" in lower or "shell" in lower or "eval" in lower:
        return SinkCategory.code_exec
    if "http" in lower or "fetch" in lower or "url" in lower or "webhook" in lower:
        return SinkCategory.network_call
    if "memory" in lower:
        return SinkCategory.memory_write
    return SinkCategory.other_medium_plus


def classify_sink(
    tool_name: str,
    args: Mapping[str, Any] | None = None,
) -> SinkSpec | None:
    """Return SinkSpec for any tool with risk >= medium, or None for low-risk tools."""
    lower = tool_name.strip().lower()
    assessment = classify_action_risk(tool_name, args)

    if lower in _EXPLICIT_SINKS:
        cat, base_risk, sens = _EXPLICIT_SINKS[lower]
        effective_risk = (
            RiskLevel.high
            if assessment.risk == RiskLevel.high or base_risk == RiskLevel.high
            else base_risk
        )
        return SinkSpec(
            tool_name=tool_name,
            category=cat,
            risk=effective_risk,
            sensitive_args=sens,
        )

    if assessment.risk in (RiskLevel.medium, RiskLevel.high):
        return SinkSpec(
            tool_name=tool_name,
            category=_infer_category(lower),
            risk=assessment.risk,
            sensitive_args=(),
        )

    return None
