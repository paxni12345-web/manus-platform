"""Connector specifications, account linkage, OAuth PKCE start, and status transitions.

Callers: connectors package, db connector_repo, API connectors router, and UI.
Constraints: Scopes are deduplicated frozenset; status transitions follow table.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from typing import Final, Literal

from pydantic import BaseModel, Field, field_validator

from packages.contracts.common import UlidStr, UtcDateTime
from packages.contracts.errors import AppError, ErrorCode


class ConnectorAuthType(StrEnum):
    """Supported authentication mechanisms for external SaaS connectors."""

    oauth2 = "oauth2"
    api_key = "api_key"
    bot_token = "bot_token"  # noqa: S105


class ConnectorStatus(StrEnum):
    """Lifecycle state of a user or org linked connector account."""

    active = "active"
    expired = "expired"
    revoked = "revoked"
    error = "error"


ALLOWED_CONNECTOR_TRANSITIONS: Final[
    dict[ConnectorStatus, frozenset[ConnectorStatus]]
] = {
    ConnectorStatus.active: frozenset(
        {
            ConnectorStatus.active,
            ConnectorStatus.expired,
            ConnectorStatus.revoked,
            ConnectorStatus.error,
        }
    ),
    ConnectorStatus.expired: frozenset(
        {ConnectorStatus.active, ConnectorStatus.revoked, ConnectorStatus.error}
    ),
    ConnectorStatus.error: frozenset(
        {ConnectorStatus.active, ConnectorStatus.expired, ConnectorStatus.revoked}
    ),
    ConnectorStatus.revoked: frozenset({ConnectorStatus.active}),
}


def can_transition_connector_status(
    current: ConnectorStatus, target: ConnectorStatus
) -> bool:
    """Return True if transitioning connector account status is permitted."""
    return target in ALLOWED_CONNECTOR_TRANSITIONS[current]


def validate_connector_transition(
    current: ConnectorStatus, target: ConnectorStatus
) -> ConnectorStatus:
    """Validate connector status transition or raise AppError(INVALID_TRANSITION)."""
    if not can_transition_connector_status(current, target):
        raise AppError(
            ErrorCode.INVALID_TRANSITION,
            f"Illegal connector transition from {current.value!r} to {target.value!r}",
            details={"from": current.value, "to": target.value},
        )
    return target


def _normalize_scopes(value: Iterable[str]) -> frozenset[str]:
    """Deduplicate, strip, and validate non-empty scope strings."""
    cleaned = {item.strip() for item in value if isinstance(item, str) and item.strip()}
    return frozenset(cleaned)


class ConnectorToolRef(BaseModel):
    """Reference to a tool exposed by a connector with its required scopes."""

    name: str = Field(min_length=1)
    description: str = ""
    risk: Literal["low", "medium", "high"] = "low"
    required_scopes: frozenset[str] = Field(default_factory=frozenset)

    @field_validator("required_scopes", mode="before")
    @classmethod
    def _clean_scopes(cls, value: Iterable[str]) -> frozenset[str]:
        return _normalize_scopes(value)


class ConnectorSpec(BaseModel):
    """Declarative metadata for an integration connector."""

    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    auth_type: ConnectorAuthType
    scopes: frozenset[str] = Field(default_factory=frozenset)
    tools: list[ConnectorToolRef] = Field(default_factory=list)

    @field_validator("scopes", mode="before")
    @classmethod
    def _clean_scopes(cls, value: Iterable[str]) -> frozenset[str]:
        return _normalize_scopes(value)


class ConnectorAccount(BaseModel):
    """Linked external account for a user or organization (no plaintext token)."""

    id: UlidStr
    owner_type: Literal["user", "org"] = "user"
    owner_id: UlidStr
    connector_id: str = Field(min_length=1)
    status: ConnectorStatus = ConnectorStatus.active
    scopes_granted: frozenset[str] = Field(default_factory=frozenset)
    expires_at: UtcDateTime | None = None
    created_at: UtcDateTime | None = None

    @field_validator("scopes_granted", mode="before")
    @classmethod
    def _clean_scopes(cls, value: Iterable[str]) -> frozenset[str]:
        return _normalize_scopes(value)

    def can_transition_to(self, target: ConnectorStatus) -> bool:
        """Return True if this account can transition to target status."""
        return can_transition_connector_status(self.status, target)


class OAuthStartRequest(BaseModel):
    """Request to initiate an OAuth2 PKCE authorization flow for a connector."""

    connector_id: str = Field(min_length=1)
    scopes: frozenset[str] = Field(default_factory=frozenset)
    redirect_uri: str | None = None

    @field_validator("scopes", mode="before")
    @classmethod
    def _clean_scopes(cls, value: Iterable[str]) -> frozenset[str]:
        return _normalize_scopes(value)


class OAuthStartResult(BaseModel):
    """Authorization URL and CSRF state returned to start an OAuth2 PKCE flow."""

    authorize_url: str = Field(min_length=1)
    state: str = Field(min_length=1)
    expires_at: UtcDateTime | None = None


__all__ = [
    "ALLOWED_CONNECTOR_TRANSITIONS",
    "ConnectorAccount",
    "ConnectorAuthType",
    "ConnectorSpec",
    "ConnectorStatus",
    "ConnectorToolRef",
    "OAuthStartRequest",
    "OAuthStartResult",
    "can_transition_connector_status",
    "validate_connector_transition",
]
