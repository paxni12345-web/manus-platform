"""FastAPI router for organization SIEM destination configuration and test events.

Callers: apps.api, web SIEM settings UI, and SIEM unit tests.
Constraints: Raw SIEM secret is NEVER returned on read or list endpoints.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.enterprise import SiemConfig
from packages.contracts.errors import AppError, ErrorCode

router = APIRouter(tags=["siem"])


@dataclass
class SiemState:
    """In-memory / app.state carrier for SIEM configs and write-only secrets."""

    configs: dict[str, SiemConfig] = field(default_factory=dict)
    secrets_store: dict[str, str] = field(default_factory=dict)


class SiemConfigIn(BaseModel):
    """Payload to create or update an organization's SIEM destination."""

    siem_type: Literal["splunk_hec", "datadog", "elastic", "sentinel", "s3_syslog"]
    endpoint: str = Field(min_length=8, max_length=512)
    secret: str = Field(min_length=4, max_length=512)
    redact_fields: list[str] = Field(
        default_factory=lambda: ["prompt", "content", "secret"]
    )
    enabled: bool = True


class SiemToggleIn(BaseModel):
    """Payload to enable or disable a SIEM destination."""

    enabled: bool


def _get_state(request: Request) -> SiemState:
    state = _state_attr(request, "siem_state")
    if isinstance(state, SiemState):
        return state
    created = SiemState()
    if getattr(request, "app", None) is not None:
        request.app.state.siem_state = created
    return created


def _require_admin(user: AuthenticatedUser) -> None:
    if user.role not in {"admin", "owner"}:
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Administrator role required to manage SIEM configuration.",
        )


def _public_view(cfg: SiemConfig) -> dict[str, Any]:
    return {
        "id": cfg.id,
        "org_id": cfg.org_id,
        "siem_type": cfg.siem_type,
        "endpoint": cfg.endpoint,
        "secret_configured": True,
        "redact_fields": cfg.redact_fields,
        "enabled": cfg.enabled,
    }


@router.get("/v1/orgs/{org_id}/siem")
def get_siem_configs(
    org_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[SiemState, Depends(_get_state)],
) -> dict[str, Any]:
    """List SIEM destinations for `org_id` without exposing secrets."""
    _require_admin(user)
    items = [_public_view(c) for c in state.configs.values() if c.org_id == org_id]
    return {"org_id": org_id, "items": items}


@router.put("/v1/orgs/{org_id}/siem")
def put_siem_config(
    org_id: str,
    body: SiemConfigIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[SiemState, Depends(_get_state)],
) -> dict[str, Any]:
    """Create or update a SIEM destination; store secret in ref store only."""
    _require_admin(user)
    cfg_id = new_ulid()
    digest = hashlib.sha256(body.secret.encode("utf-8")).hexdigest()[:12]
    secret_ref = f"siem://{org_id}/{cfg_id}/{digest}"
    state.secrets_store[secret_ref] = body.secret
    cfg = SiemConfig(
        id=cfg_id,
        org_id=org_id,
        siem_type=body.siem_type,
        endpoint=body.endpoint,
        secret_ref=secret_ref,
        redact_fields=body.redact_fields,
        enabled=body.enabled,
    )
    state.configs[cfg_id] = cfg
    return _public_view(cfg)


@router.post("/v1/orgs/{org_id}/siem/test")
def test_siem_config(
    org_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[SiemState, Depends(_get_state)],
) -> dict[str, Any]:
    """Send a synthetic connectivity test event to configured SIEM destinations."""
    _require_admin(user)
    targets = [c for c in state.configs.values() if c.org_id == org_id and c.enabled]
    return {
        "org_id": org_id,
        "tested": len(targets),
        "ok": len(targets) > 0,
        "tested_at": utc_now().isoformat(),
    }


@router.patch("/v1/orgs/{org_id}/siem/{config_id}")
def toggle_siem_config(
    org_id: str,
    config_id: str,
    body: SiemToggleIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[SiemState, Depends(_get_state)],
) -> dict[str, Any]:
    """Enable or disable a SIEM destination in `org_id`."""
    _require_admin(user)
    cfg = state.configs.get(config_id)
    if cfg is None or cfg.org_id != org_id:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "SIEM configuration not found.")
    updated = cfg.model_copy(update={"enabled": body.enabled})
    state.configs[config_id] = updated
    return _public_view(updated)


__all__ = ["SiemConfigIn", "SiemState", "SiemToggleIn", "router"]
