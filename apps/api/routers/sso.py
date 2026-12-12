"""FastAPI router for organization SSO configuration, domain verification, and login.

Callers: apps.api.routers, web SSO wizard, and unit tests.
Constraints: <= 300 LOC; enforces IDOR checks; isolated from agent_core/tools.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Form, Query, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Role
from packages.orgs.sso.domain_verification import DomainVerificationService as _DV
from packages.orgs.sso.enforcement import SsoEnforcementService as _SE
from packages.orgs.sso.jit_provisioning import (
    JitProvisioningConfig,
    JitProvisioningService,
)
from packages.orgs.sso.oidc import (
    OidcConfig,
    OidcDiscoveryDoc,
    build_authorization_url,
    generate_pkce_pair,
    verify_id_token,
)
from packages.orgs.sso.saml import SamlConfig, SamlService

router = APIRouter(tags=["sso"])
_DENIED_MSG = "Insufficient permissions to manage SSO for this organization."


@dataclass
class SsoState:
    """In-memory / app.state carrier for SSO connections and verification services."""

    connections: dict[str, dict[str, Any]] = field(default_factory=dict)
    pending_oidc: dict[str, dict[str, str]] = field(default_factory=dict)
    domain_verifier: _DV = field(default_factory=_DV)
    saml_service: SamlService = field(default_factory=SamlService)
    jit_service: JitProvisioningService = field(default_factory=JitProvisioningService)
    enforcement_service: _SE = field(default_factory=_SE)


class SsoConfigIn(BaseModel):
    """Payload to create or update an organization's SSO configuration."""

    type: Literal["oidc", "saml"]
    domain: str = Field(min_length=3, max_length=255)
    config: dict[str, Any] = Field(default_factory=dict)
    sso_enforced: bool = False


class DomainVerifyIn(BaseModel):
    """Payload to verify an organization's DNS TXT domain record."""

    domain: str = Field(min_length=3, max_length=255)
    txt_records: list[str] = Field(default_factory=list)


_NFOUND, _DENIED = ErrorCode.NOT_FOUND_TASK, ErrorCode.ORG_PERMISSION_DENIED


def _get_sso_state(request: Request) -> SsoState:
    state = _state_attr(request, "sso_state")
    if isinstance(state, SsoState):
        return state
    created = SsoState()
    if getattr(request, "app", None) is not None:
        request.app.state.sso_state = created
    return created


def _require_org_admin(
    request: Request, org_id: str, user: AuthenticatedUser
) -> Member:
    """Enforce IDOR check: caller must own or administer `org_id`."""
    orgs_store = _state_attr(request, "orgs_store")
    if isinstance(orgs_store, dict):
        matched = next(
            (o for o in orgs_store.values() if org_id in (o.get("id"), o.get("slug"))),
            None,
        )
        if matched is None:
            raise AppError(_NFOUND, f"Organization '{org_id}' not found.")
        if matched.get("owner_id") != user.id and user.id not in matched.get(
            "admins", []
        ):
            raise AppError(_DENIED, _DENIED_MSG)
    elif user.role not in {"admin", "owner"}:
        # When no orgs_store is attached, fall back to org_owners map if present.
        org_owners = _state_attr(request, "org_owners")
        if isinstance(org_owners, dict) and org_owners.get(org_id) != user.id:
            raise AppError(_DENIED, _DENIED_MSG)
    return Member(
        org_id=org_id, user_id=UserId(user.id), role=Role.owner, status="active"
    )


@router.get("/v1/orgs/{org_id}/sso")
def get_org_sso(
    org_id: str,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[SsoState, Depends(_get_sso_state)],
) -> dict[str, Any]:
    """Return SSO configuration and domain verification status for `org_id`."""
    _require_org_admin(request, org_id, user)
    conn, enforced = (
        state.connections.get(org_id),
        state.enforcement_service.is_enforced(org_id),
    )
    if conn is None:
        return {"org_id": org_id, "configured": False, "sso_enforced": enforced}
    domain = str(conn["domain"])
    return {
        "org_id": org_id,
        "configured": True,
        "type": conn["type"],
        "domain": domain,
        "verified": state.domain_verifier.is_domain_verified(org_id, domain),
        "sso_enforced": enforced,
        "txt_record_name": conn.get("txt_record_name"),
        "txt_value": conn.get("txt_value"),
    }


@router.put("/v1/orgs/{org_id}/sso")
def put_org_sso(
    org_id: str,
    body: SsoConfigIn,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[SsoState, Depends(_get_sso_state)],
) -> dict[str, Any]:
    """Create or update SSO configuration and issue DNS TXT challenge."""
    actor = _require_org_admin(request, org_id, user)
    ch = state.domain_verifier.create_challenge(org_id, body.domain)
    state.enforcement_service.set_enforced(org_id, actor, body.sso_enforced)
    base = {
        "org_id": org_id,
        "type": body.type,
        "domain": ch.domain,
        "txt_record_name": ch.txt_record_name,
        "txt_value": ch.txt_value,
    }
    state.connections[org_id] = {**base, "config": dict(body.config)}
    return {**base, "verified": False, "sso_enforced": body.sso_enforced}


@router.post("/v1/orgs/{org_id}/sso/domain/verify")
def verify_org_sso_domain(
    org_id: str,
    body: DomainVerifyIn,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    state: Annotated[SsoState, Depends(_get_sso_state)],
) -> dict[str, Any]:
    """Verify domain ownership via DNS TXT record values."""
    _require_org_admin(request, org_id, user)
    rec = state.domain_verifier.verify_domain(org_id, body.domain, body.txt_records)
    v_at = rec.verified_at.isoformat() if rec.verified_at else None
    return {
        "org_id": org_id,
        "domain": rec.domain,
        "verified": rec.is_verified,
        "verified_at": v_at,
    }


def _require_conn(state: SsoState, org_id: str) -> tuple[dict[str, Any], str]:
    conn = state.connections.get(org_id)
    if conn is None:
        raise AppError(_NFOUND, f"SSO is not configured for '{org_id}'.")
    domain = str(conn["domain"])
    state.domain_verifier.require_verified_domain(org_id, domain)
    return conn, domain


def _provision_response(
    state: SsoState,
    org_id: str,
    auth_method: str,
    email: str,
    name: str,
    groups: list[str],
    domain: str,
) -> dict[str, Any]:
    prov = state.jit_service.provision_user(
        org_id=org_id,
        email=email,
        name=name,
        groups=groups,
        config=JitProvisioningConfig(allowed_domains=[domain]),
    )
    return {
        "authenticated": True,
        "auth_method": auth_method,
        "org_id": org_id,
        "user_id": prov.user_id,
        "email": prov.email,
        "role": prov.member.role.value,
    }


@router.get("/v1/sso/{org_id}/login")
def sso_login(
    org_id: str, state: Annotated[SsoState, Depends(_get_sso_state)]
) -> dict[str, Any]:
    """Initiate OIDC or SAML SSO login for `org_id`."""
    conn, _domain = _require_conn(state, org_id)
    if conn["type"] != "oidc":
        return {
            "type": "saml",
            "redirect_url": SamlConfig.model_validate(conn["config"]).idp_sso_url,
        }
    cfg = OidcConfig.model_validate(conn["config"])
    pkce = generate_pkce_pair()
    l_state, nonce = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
    state.pending_oidc[l_state] = {
        "org_id": org_id,
        "nonce": nonce,
        "code_verifier": pkce.code_verifier,
    }
    b, raw = cfg.issuer.rstrip("/"), conn["config"]
    auth_ep = str(raw.get("authorization_endpoint") or f"{b}/authorize")
    doc = OidcDiscoveryDoc(
        issuer=cfg.issuer,
        authorization_endpoint=auth_ep,
        token_endpoint=str(raw.get("token_endpoint") or f"{b}/token"),
        jwks_uri=str(raw.get("jwks_uri") or f"{b}/jwks.json"),
    )
    url = build_authorization_url(doc, cfg, state=l_state, nonce=nonce, pkce=pkce)
    return {"type": "oidc", "redirect_url": url, "state": l_state}


def _handle_sso_callback(
    org_id: str,
    state: SsoState,
    id_token: str | None,
    login_state: str | None,
    raw_saml: str | None,
) -> dict[str, Any]:
    conn, domain = _require_conn(state, org_id)
    if conn["type"] == "oidc":
        if not id_token or not login_state or login_state not in state.pending_oidc:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "Missing or invalid OIDC state."
            )
        pending = state.pending_oidc.pop(login_state)
        if pending["org_id"] != org_id:
            raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "OIDC state org mismatch.")
        claims = verify_id_token(
            id_token,
            config=OidcConfig.model_validate(conn["config"]),
            expected_nonce=pending["nonce"],
        )
        email = claims.email or f"{claims.sub}@{domain}"
        return _provision_response(
            state, org_id, "oidc", email, claims.name or email, claims.groups, domain
        )
    if not raw_saml:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Missing SAMLResponse payload.")
    a = state.saml_service.parse_and_verify_response(
        raw_saml, config=SamlConfig.model_validate(conn["config"])
    )
    return _provision_response(
        state, org_id, "saml", a.email, a.email, a.attributes.get("groups", []), domain
    )


@router.get("/v1/sso/{org_id}/callback")
def sso_callback(
    org_id: str,
    state: Annotated[SsoState, Depends(_get_sso_state)],
    id_token: Annotated[str | None, Query()] = None,
    login_state: Annotated[str | None, Query(alias="state")] = None,
    saml_response: Annotated[str | None, Query(alias="SAMLResponse")] = None,
) -> dict[str, Any]:
    """Verify OIDC ID token or SAMLResponse (GET) and JIT-provision the user."""
    return _handle_sso_callback(org_id, state, id_token, login_state, saml_response)


@router.post("/v1/sso/{org_id}/callback")
def sso_callback_post(
    org_id: str,
    state: Annotated[SsoState, Depends(_get_sso_state)],
    saml_response: Annotated[str | None, Form(alias="SAMLResponse")] = None,
) -> dict[str, Any]:
    """Verify SAMLResponse (POST) and JIT-provision the user."""
    return _handle_sso_callback(org_id, state, None, None, saml_response)


__all__ = ["DomainVerifyIn", "SsoConfigIn", "SsoState", "router"]
