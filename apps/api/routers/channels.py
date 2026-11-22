"""FastAPI router for authenticated channel management endpoints.

Callers: apps.api.app_factory, Web settings/channels UI, API unit tests.
Constraints: Never imports agent_core, tools, llm, context, or sandbox.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.channels.identity_linking import IdentityLinker
from packages.channels.metrics import ChannelMetrics
from packages.contracts.channels import ChannelConfig, ChannelKind, GroupPolicyMode
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(prefix="/v1/channels", tags=["channels"])


class ChannelConfigUpsertIn(BaseModel):
    """Payload for creating or updating a channel configuration."""

    channel: ChannelKind
    enabled: bool = False
    credentials_ref: str = Field(min_length=3, max_length=128)
    allowed_users: list[str] = Field(default_factory=list, max_length=500)
    group_policy: GroupPolicyMode = GroupPolicyMode.mention_only


def _get_store(request: Request) -> dict[tuple[str, str], dict[str, Any]]:
    store = _state_attr(request, "channel_configs_store")
    if isinstance(store, dict):
        return store
    created: dict[tuple[str, str], dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.channel_configs_store = created
    return created


def _get_linker(request: Request) -> IdentityLinker:
    linker = _state_attr(request, "channel_linker")
    if isinstance(linker, IdentityLinker):
        return linker
    created = IdentityLinker()
    if getattr(request, "app", None) is not None:
        request.app.state.channel_linker = created
    return created


def _get_metrics(request: Request) -> ChannelMetrics:
    metrics = _state_attr(request, "channel_metrics")
    if isinstance(metrics, ChannelMetrics):
        return metrics
    created = ChannelMetrics()
    if getattr(request, "app", None) is not None:
        request.app.state.channel_metrics = created
    return created


@router.get("/configs")
def list_channel_configs(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[tuple[str, str], dict[str, Any]], Depends(_get_store)],
) -> dict[str, Any]:
    """List channel configurations owned by the authenticated user."""
    items = [cfg for (owner_id, _ch), cfg in store.items() if owner_id == user.id]
    return {"configs": items}


@router.put("/configs")
def upsert_channel_config(
    body: ChannelConfigUpsertIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[tuple[str, str], dict[str, Any]], Depends(_get_store)],
    x_reauth_token: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Create or update a channel configuration; credential changes require re-auth."""
    key = (user.id, body.channel.value)
    existing = store.get(key)
    if existing is not None and existing.get("credentials_ref") != body.credentials_ref:
        if not x_reauth_token or not x_reauth_token.strip():
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED,
                "Re-authentication required to change channel credentials.",
            )

    validated = ChannelConfig(
        channel=body.channel,
        org_id=user.id,
        enabled=body.enabled,
        credentials_ref=body.credentials_ref,
        allowed_users=body.allowed_users,
        group_policy=body.group_policy,
    )
    record = {"owner_id": user.id, **validated.model_dump(mode="json")}
    store[key] = record
    return record


@router.post("/{channel}/link")
def create_link_code(
    channel: ChannelKind,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    linker: Annotated[IdentityLinker, Depends(_get_linker)],
) -> dict[str, Any]:
    """Issue a short-lived one-time code to link an external account."""
    pending = linker.issue_code(user_id=user.id, channel=channel)
    return {
        "channel": channel.value,
        "code": pending.code,
        "expires_in_seconds": linker.ttl_seconds,
    }


@router.get("/{channel}/health")
def get_channel_health(
    channel: ChannelKind,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[dict[tuple[str, str], dict[str, Any]], Depends(_get_store)],
    metrics: Annotated[ChannelMetrics, Depends(_get_metrics)],
) -> dict[str, Any]:
    """Return channel configuration status and telemetry for the current user."""
    cfg = store.get((user.id, channel.value))
    return {
        "channel": channel.value,
        "configured": cfg is not None,
        "enabled": bool(cfg.get("enabled", False)) if cfg else False,
        "metrics": metrics.snapshot(channel),
    }


__all__ = ["ChannelConfigUpsertIn", "router"]
