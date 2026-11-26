"""FastAPI router for reseller partners, child orgs, quotas, reports, and themes.

Callers: apps.api, admin partner console, and test_partners.
Constraints: Partner API key is strictly bound to one partner_id (no cross-partner).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, Field

from apps.api.deps import _state_attr
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.marketplace import PartnerAccount, WhiteLabelTheme

router = APIRouter(tags=["partners"])


@dataclass
class PartnerState:
    """In-memory / app.state store for partner accounts, keys, orgs, and themes."""

    partners: dict[str, PartnerAccount] = field(default_factory=dict)
    api_keys: dict[str, str] = field(default_factory=dict)  # api_key -> partner_id
    partner_orgs: dict[str, list[str]] = field(default_factory=dict)
    themes: dict[str, WhiteLabelTheme] = field(default_factory=dict)


class PartnerOrgAttachIn(BaseModel):
    """Payload to attach a child organization to a partner account."""

    org_id: str = Field(min_length=1, max_length=128)


class WhiteLabelThemeIn(BaseModel):
    """Payload to configure partner white-label branding."""

    brand_name: str = Field(min_length=1, max_length=120)
    logo_url: str = Field(min_length=1, max_length=512)
    primary_hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    background_hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    text_hex: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    custom_domain: str | None = Field(default=None, max_length=255)


def _get_state(request: Request) -> PartnerState:
    state = _state_attr(request, "partner_state")
    if isinstance(state, PartnerState):
        return state
    created = PartnerState()
    if getattr(request, "app", None) is not None:
        request.app.state.partner_state = created
    return created


def _require_partner_scope(
    partner_id: str,
    state: PartnerState,
    x_partner_key: Annotated[str | None, Header(alias="X-Partner-Key")] = None,
) -> PartnerAccount:
    if not x_partner_key or x_partner_key not in state.api_keys:
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED, "Valid X-Partner-Key header required."
        )
    bound_partner = state.api_keys[x_partner_key]
    if bound_partner != partner_id:
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            "Partner API key cannot access another partner's resources.",
        )
    account = state.partners.get(partner_id)
    if account is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Partner account not found.")
    return account


@router.get("/v1/partners/{partner_id}/orgs")
def list_partner_orgs(
    partner_id: str,
    state: Annotated[PartnerState, Depends(_get_state)],
    x_partner_key: Annotated[str | None, Header(alias="X-Partner-Key")] = None,
) -> dict[str, Any]:
    """List child organizations managed by `partner_id`."""
    _require_partner_scope(partner_id, state, x_partner_key)
    orgs = state.partner_orgs.get(partner_id, [])
    return {"partner_id": partner_id, "count": len(orgs), "org_ids": list(orgs)}


@router.post("/v1/partners/{partner_id}/orgs")
def attach_partner_org(
    partner_id: str,
    body: PartnerOrgAttachIn,
    state: Annotated[PartnerState, Depends(_get_state)],
    x_partner_key: Annotated[str | None, Header(alias="X-Partner-Key")] = None,
) -> dict[str, Any]:
    """Attach a child organization to `partner_id`."""
    _require_partner_scope(partner_id, state, x_partner_key)
    orgs = state.partner_orgs.setdefault(partner_id, [])
    if body.org_id not in orgs:
        orgs.append(body.org_id)
    return {"partner_id": partner_id, "org_id": body.org_id}


@router.get("/v1/partners/{partner_id}/quotas")
def get_partner_quotas(
    partner_id: str,
    state: Annotated[PartnerState, Depends(_get_state)],
    x_partner_key: Annotated[str | None, Header(alias="X-Partner-Key")] = None,
) -> dict[str, Any]:
    """Return partner seat/usage quota summary."""
    account = _require_partner_scope(partner_id, state, x_partner_key)
    org_count = len(state.partner_orgs.get(partner_id, []))
    return {
        "partner_id": partner_id,
        "tier": account.tier,
        "managed_orgs": org_count,
        "max_orgs": 100,
    }


@router.get("/v1/partners/{partner_id}/reports")
def get_partner_reports(
    partner_id: str,
    state: Annotated[PartnerState, Depends(_get_state)],
    x_partner_key: Annotated[str | None, Header(alias="X-Partner-Key")] = None,
) -> dict[str, Any]:
    """Return partner commission and usage report summary."""
    account = _require_partner_scope(partner_id, state, x_partner_key)
    return {
        "partner_id": partner_id,
        "commission_rate": str(account.commission_rate),
        "managed_orgs": len(state.partner_orgs.get(partner_id, [])),
    }


@router.put("/v1/partners/{partner_id}/theme")
def upsert_partner_theme(
    partner_id: str,
    body: WhiteLabelThemeIn,
    state: Annotated[PartnerState, Depends(_get_state)],
    x_partner_key: Annotated[str | None, Header(alias="X-Partner-Key")] = None,
) -> dict[str, Any]:
    """Update white-label branding theme for `partner_id`."""
    _require_partner_scope(partner_id, state, x_partner_key)
    theme = WhiteLabelTheme(
        partner_id=partner_id,
        brand_name=body.brand_name,
        logo_url=body.logo_url,
        primary_hex=body.primary_hex,
        background_hex=body.background_hex,
        text_hex=body.text_hex,
        custom_domain=body.custom_domain,
    )
    state.themes[partner_id] = theme
    return theme.model_dump(mode="json")
