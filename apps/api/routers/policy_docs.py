"""FastAPI router for `/v1/orgs/{org_id}/security` policy DSL CRUD, lint, simulate.

Callers: apps.api.routers, web security policy editor, and unit tests.
Constraints: Org-admin RBAC/IDOR guard; simulate is read-only; never import agent_core.
"""

from __future__ import annotations

import hashlib
import re
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Role
from packages.contracts.security_ext2 import (
    PolicyAction,
    PolicyDecision,
    PolicyDoc,
    TaintSource,
)

router = APIRouter(prefix="/v1/orgs/{org_id}/security", tags=["security-policy"])

_ADMIN_ROLES = frozenset({Role.owner.value, Role.admin.value})
_RULE_RE = re.compile(
    r"^(allow|ask|deny)\s+(tool|domain)\s+([A-Za-z0-9_.*:-]+)(?:\s+when\s+(.+))?$"
)


class PolicyDocUpdateIn(BaseModel):
    """Payload to publish a new policy doc version or roll back to a prior one."""

    source: str = Field(default="", max_length=64000)
    status: str = Field(default="active", pattern="^(draft|active)$")
    rollback_version: int | None = Field(default=None, ge=1)


class PolicyLintIn(BaseModel):
    """Payload to statically lint a policy DSL document."""

    source: str = Field(min_length=1, max_length=64000)


class PolicySimulateIn(BaseModel):
    """Read-only simulation input for testing policy decisions against an event."""

    tool_name: str = Field(min_length=1, max_length=128)
    taint_sources: list[TaintSource] = Field(default_factory=list)
    domain: str = Field(default="", max_length=256)
    source: str | None = Field(default=None, max_length=64000)


def _get_store(request: Request) -> dict[str, list[dict[str, Any]]]:
    store = _state_attr(request, "policy_docs_store")
    if isinstance(store, dict):
        return store
    created: dict[str, list[dict[str, Any]]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.policy_docs_store = created
    return created


def _require_org_admin(request: Request, org_id: str, user: AuthenticatedUser) -> None:
    members_store = _state_attr(request, "org_members_store")
    if isinstance(members_store, dict):
        org_members = members_store.get(org_id)
        member = org_members.get(user.id) if isinstance(org_members, dict) else None
        ok = (
            isinstance(member, dict)
            and member.get("status", "active") == "active"
            and member.get("role") in _ADMIN_ROLES
        )
    else:
        ok = user.role in _ADMIN_ROLES
    if not ok:
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Organization admin permission required",
        )


def _lint_source(source: str) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    rule_count = 0
    for idx, raw_line in enumerate(source.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = _RULE_RE.match(line)
        if match is None:
            msg = "Expected '<allow|ask|deny> <tool|domain> <target> [when <cond>]'"
            errors.append({"line": idx, "message": msg})
            continue
        rule_count += 1
        if match.group(3) == "*" and match.group(1) == "allow":
            warnings.append(
                {"line": idx, "message": "Wildcard 'allow' rule grants broad access"}
            )
    if rule_count == 0 and not errors:
        warnings.append({"line": 1, "message": "Policy contains no active rules"})
    return {"valid": not errors, "errors": errors, "warnings": warnings}


def _evaluate_source(
    source: str,
    *,
    tool_name: str,
    taint_sources: list[TaintSource],
    domain: str,
) -> PolicyDecision:
    untrusted = {
        TaintSource.untrusted_web,
        TaintSource.untrusted_file,
        TaintSource.untrusted_tool,
    }
    has_untrusted = any(src in untrusted for src in taint_sources)
    has_secret = TaintSource.secret in taint_sources
    matched: list[str] = []
    action = PolicyAction.allow

    for raw_line in source.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = _RULE_RE.match(line)
        if match is None:
            continue
        rule_action, kind, target, cond = match.groups()
        target_hit = (kind == "tool" and target in {tool_name, "*"}) or (
            kind == "domain" and bool(domain) and target in {domain, "*"}
        )
        if not target_hit:
            continue
        if cond:
            cond_norm = cond.strip().lower()
            if cond_norm == "tainted" and not has_untrusted:
                continue
            if cond_norm == "secret" and not has_secret:
                continue
        matched.append(line)
        candidate = PolicyAction(rule_action)
        if candidate == PolicyAction.deny:
            action = PolicyAction.deny
        elif candidate == PolicyAction.ask and action != PolicyAction.deny:
            action = PolicyAction.ask

    if not matched and has_untrusted:
        action = PolicyAction.ask
        reason = "Untrusted external content influenced this action"
        explanation = (
            "This action uses information from an external source "
            "and needs your review."
        )
    elif matched:
        reason = f"Matched {len(matched)} policy rule(s)"
        explanation = (
            "Blocked by organization security policy."
            if action == PolicyAction.deny
            else "Requires your approval under organization policy."
            if action == PolicyAction.ask
            else "Allowed by organization security policy."
        )
    else:
        reason = "No restrictive policy rule matched"
        explanation = "Allowed by default organization policy."

    return PolicyDecision(
        action=action,
        matched_rules=matched,
        reason=reason,
        explanation_user=explanation,
        taint_sources=list(taint_sources),
    )


@router.get("/policy")
def get_policy_doc(
    org_id: str,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, list[dict[str, Any]]], Depends(_get_store)],
) -> dict[str, Any]:
    """Fetch the active PolicyDoc and version history for `org_id`."""
    _require_org_admin(request, org_id, user)
    versions = store.get(org_id, [])
    active = next(
        (v for v in reversed(versions) if v.get("status") == "active"),
        versions[-1] if versions else None,
    )
    return {"org_id": org_id, "active": active, "versions": list(reversed(versions))}


@router.put("/policy")
def put_policy_doc(
    org_id: str,
    body: PolicyDocUpdateIn,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, list[dict[str, Any]]], Depends(_get_store)],
) -> dict[str, Any]:
    """Publish a new PolicyDoc version or roll back to `rollback_version`."""
    _require_org_admin(request, org_id, user)
    versions = store.setdefault(org_id, [])
    source = body.source

    if body.rollback_version is not None:
        target = next(
            (v for v in versions if v["version"] == body.rollback_version), None
        )
        if target is None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK,
                f"Policy version {body.rollback_version} not found",
            )
        source = str(target["source"])
    else:
        if not source.strip():
            raise AppError(ErrorCode.VALIDATION_ERROR, "Policy source cannot be empty")
        lint = _lint_source(source)
        if not lint["valid"]:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Policy syntax error on line {lint['errors'][0]['line']}",
            )

    if body.status == "active" or body.rollback_version is not None:
        for item in versions:
            if item.get("status") == "active":
                item["status"] = "archived"

    next_ver = (versions[-1]["version"] + 1) if versions else 1
    digest = hashlib.sha256(source.encode("utf-8")).hexdigest()[:16]
    doc = PolicyDoc(
        id=new_ulid(),
        org_id=org_id,
        version=next_ver,
        source=source,
        compiled_ref=f"sha256:{digest}",
        status="active" if body.rollback_version is not None else body.status,
        created_by=user.id,
        created_at=utc_now(),
    )
    record = doc.model_dump(mode="json")
    versions.append(record)
    return record


@router.post("/policies/lint")
def lint_policy_doc(
    org_id: str,
    body: PolicyLintIn,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> dict[str, Any]:
    """Statically lint a policy DSL document without mutating state."""
    _require_org_admin(request, org_id, user)
    return _lint_source(body.source)


@router.post("/policies/simulate")
def simulate_policy_doc(
    org_id: str,
    body: PolicySimulateIn,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[str, list[dict[str, Any]]], Depends(_get_store)],
) -> dict[str, Any]:
    """Simulate policy evaluation without mutating stored policy docs."""
    _require_org_admin(request, org_id, user)
    source = body.source
    if source is None:
        versions = store.get(org_id, [])
        active = next(
            (v for v in reversed(versions) if v.get("status") == "active"),
            None,
        )
        source = str(active["source"]) if active is not None else ""
    decision = _evaluate_source(
        source,
        tool_name=body.tool_name,
        taint_sources=body.taint_sources,
        domain=body.domain,
    )
    return decision.model_dump(mode="json")


__all__ = ["PolicyDocUpdateIn", "PolicyLintIn", "PolicySimulateIn", "router"]
