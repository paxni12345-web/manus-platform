"""FastAPI router for organization DLP policy, redacted findings, and text testing.

Callers: apps.api, web DLP settings UI, and DLP unit tests.
Constraints: Admin-only; findings NEVER store or return raw sensitive values.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import utc_now
from packages.contracts.enterprise import (
    DlpAction,
    DlpFinding,
    DlpPolicy,
    DlpRule,
    DlpScanPoint,
)
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(tags=["dlp"])

_PATTERNS: dict[str, re.Pattern[str]] = {
    "thai_nid": re.compile(r"\b\d{1}-?\d{4}-?\d{5}-?\d{2}-?\d{1}\b"),
    "api_key": re.compile(r"\b(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,})\b"),
    "credit_card": re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
}


@dataclass
class DlpState:
    """In-memory / app.state carrier for org DLP policies and redacted findings."""

    policies: dict[str, DlpPolicy] = field(default_factory=dict)
    findings: dict[str, list[DlpFinding]] = field(default_factory=dict)


class DlpPolicyIn(BaseModel):
    """Payload to update an organization's DLP policy."""

    rules: list[DlpRule] = Field(default_factory=list)
    default_action: DlpAction = DlpAction.warn


class DlpTestIn(BaseModel):
    """Payload to test sample text against an organization's DLP policy."""

    text: str = Field(min_length=1, max_length=20_000)
    scan_point: DlpScanPoint = DlpScanPoint.user_prompt


def _get_dlp_state(request: Request) -> DlpState:
    state = _state_attr(request, "dlp_state")
    if isinstance(state, DlpState):
        return state
    created = DlpState()
    if getattr(request, "app", None) is not None:
        request.app.state.dlp_state = created
    return created


def _require_org_admin(user: AuthenticatedUser) -> None:
    if user.role not in {"admin", "owner"}:
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Administrator privileges required to manage DLP policies.",
        )


def scan_text_with_policy(
    text: str, policy: DlpPolicy, scan_point: DlpScanPoint
) -> list[DlpFinding]:
    """Evaluate `text` against enabled rules for `scan_point` without storing it."""
    findings: list[DlpFinding] = []
    for rule in policy.rules:
        if not rule.enabled or rule.scan_point != scan_point:
            continue
        pattern = _PATTERNS.get(rule.category)
        if pattern is None:
            continue
        for match in pattern.finditer(text):
            digest = hashlib.sha256(match.group(0).encode("utf-8")).hexdigest()
            findings.append(
                DlpFinding(
                    rule_id=rule.rule_id,
                    category=rule.category,
                    scan_point=scan_point,
                    action=rule.action,
                    severity=rule.severity,
                    value_hash=digest,
                    redacted_preview="[REDACTED]",
                    start_offset=match.start(),
                    end_offset=match.end(),
                )
            )
    return findings


@router.get("/v1/orgs/{org_id}/dlp-policy")
def get_dlp_policy(
    org_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[DlpState, Depends(_get_dlp_state)],
) -> dict[str, Any]:
    """Return the active DLP policy for `org_id`."""
    _require_org_admin(user)
    policy = state.policies.get(org_id) or DlpPolicy(org_id=org_id)
    return policy.model_dump(mode="json")


@router.put("/v1/orgs/{org_id}/dlp-policy")
def put_dlp_policy(
    org_id: str,
    body: DlpPolicyIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[DlpState, Depends(_get_dlp_state)],
) -> dict[str, Any]:
    """Update and version-bump the DLP policy for `org_id`."""
    _require_org_admin(user)
    prev = state.policies.get(org_id)
    next_ver = (prev.version + 1) if prev is not None else 1
    updated = DlpPolicy(
        org_id=org_id,
        version=next_ver,
        rules=body.rules,
        updated_by=user.id,
        default_action=body.default_action,
    )
    state.policies[org_id] = updated
    return updated.model_dump(mode="json")


@router.get("/v1/orgs/{org_id}/dlp-findings")
def list_dlp_findings(
    org_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[DlpState, Depends(_get_dlp_state)],
) -> dict[str, Any]:
    """Return redacted DLP finding summaries (never raw matched values)."""
    _require_org_admin(user)
    items = [f.model_dump(mode="json") for f in state.findings.get(org_id, [])]
    return {"org_id": org_id, "count": len(items), "items": items}


@router.post("/v1/orgs/{org_id}/dlp/test")
def test_dlp_policy(
    org_id: str,
    body: DlpTestIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[DlpState, Depends(_get_dlp_state)],
) -> dict[str, Any]:
    """Evaluate sample text against `org_id` DLP policy without persisting input."""
    _require_org_admin(user)
    policy = state.policies.get(org_id) or DlpPolicy(org_id=org_id)
    matches = scan_text_with_policy(body.text, policy, body.scan_point)
    return {
        "org_id": org_id,
        "evaluated_at": utc_now().isoformat(),
        "persisted": False,
        "matched_count": len(matches),
        "findings": [m.model_dump(mode="json") for m in matches],
    }


__all__ = ["DlpPolicyIn", "DlpState", "DlpTestIn", "router", "scan_text_with_policy"]
