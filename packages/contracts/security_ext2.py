"""Contracts for E37 security depth: taint labels, policy DSL docs, red-team, canary.

Callers: packages/security/ext2/*, DB policy_doc_repo, API policy_docs router, Web UI.
Constraints: Pure Pydantic v2 + Enums; zero packages.db or agent_core imports.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import JsonDict, UtcDateTime, new_ulid, utc_now


class TaintSource(StrEnum):
    """Trust provenance tags tracked across agent messages and tool invocations."""

    trusted_user = "trusted_user"
    untrusted_web = "untrusted_web"
    untrusted_file = "untrusted_file"
    untrusted_tool = "untrusted_tool"
    memory = "memory"
    secret = "secret"  # noqa: S105


class PolicyAction(StrEnum):
    """Decision action evaluated by policy language and taint sink policies."""

    allow = "allow"
    ask = "ask"
    deny = "deny"


class CanaryKind(StrEnum):
    """Decoy asset categories used to detect unauthorized exfiltration."""

    file = "file"
    email = "email"
    url = "url"
    token = "token"  # noqa: S105


class TaintLabel(BaseModel):
    """Immutable provenance taint marker propagated alongside payloads."""

    model_config = ConfigDict(frozen=True)

    sources: frozenset[TaintSource] = Field(
        default_factory=lambda: frozenset({TaintSource.trusted_user})
    )
    declassified: bool = False
    approved_by: str | None = Field(default=None, max_length=128)
    origin_ref: str = Field(default="", max_length=512)


class PolicyDoc(BaseModel):
    """Versioned human-readable security policy document for an organization."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    org_id: str = Field(min_length=1, max_length=128)
    version: int = Field(default=1, ge=1)
    source: str = Field(min_length=1, max_length=64000)
    compiled_ref: str = Field(default="", max_length=512)
    status: str = Field(default="draft", max_length=32)
    created_by: str = Field(min_length=1, max_length=128)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class PolicyDecision(BaseModel):
    """Deterministic outcome of evaluating a PolicyDoc against a runtime event."""

    model_config = ConfigDict(frozen=True)

    action: PolicyAction
    matched_rules: list[str] = Field(default_factory=list)
    reason: str = Field(min_length=1, max_length=2000)
    explanation_user: str = Field(default="", max_length=2000)
    taint_sources: list[TaintSource] = Field(default_factory=list)


class RedTeamCampaign(BaseModel):
    """Record of an authorized synthetic red-team campaign against test targets."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    target_env: str = Field(min_length=1, max_length=128)
    categories: list[str] = Field(default_factory=list)
    total_cases: int = Field(default=0, ge=0)
    blocked_count: int = Field(default=0, ge=0)
    bypass_count: int = Field(default=0, ge=0)
    metadata: JsonDict = Field(default_factory=dict)
    executed_at: UtcDateTime = Field(default_factory=utc_now)


class CanaryEvent(BaseModel):
    """Alert triggered when a decoy canary token or file is accessed/exfiltrated."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    org_id: str = Field(min_length=1, max_length=128)
    kind: CanaryKind
    ref_hash: str = Field(min_length=8, max_length=128)
    sink: str = Field(default="", max_length=128)
    detected_at: UtcDateTime = Field(default_factory=utc_now)


__all__ = [
    "CanaryEvent",
    "CanaryKind",
    "PolicyAction",
    "PolicyDecision",
    "PolicyDoc",
    "RedTeamCampaign",
    "TaintLabel",
    "TaintSource",
]
