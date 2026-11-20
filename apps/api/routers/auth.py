"""Authentication HTTP router: OAuth PKCE start/callback, refresh, logout.

Sets httpOnly SameSite=Lax cookies for browser sessions, checks CSRF origin/token
headers on cookie mutations, and delegates to AuthService.
"""

from __future__ import annotations

import hmac
from typing import Annotated, Any, Final
from urllib.parse import urlparse

from fastapi import APIRouter, Body, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict

from apps.api.deps import get_app_settings, get_redis, get_uow
from apps.api.middleware.auth import AuthPrincipal, extract_credentials, require_auth
from apps.api.services.auth_service import (
    AuthService,
    InMemoryRefreshTokenStore,
    RedisRefreshTokenStore,
    RefreshTokenStore,
    TokenPair,
    user_to_profile,
)
from packages.config.settings import Settings
from packages.contracts.api import (
    AuthTokenResponse,
    OAuthCallbackRequest,
    OAuthProvider,
    OkResponse,
    UserProfileResponse,
)
from packages.contracts.errors import AppError, ErrorCode
from packages.db.unit_of_work import UnitOfWork

ACCESS_COOKIE_NAME: Final = "manus_access_token"
REFRESH_COOKIE_NAME: Final = "manus_refresh_token"
SESSION_COOKIE_NAME: Final = "manus_session"
OAUTH_STATE_COOKIE_NAME: Final = "manus_oauth_state"
CSRF_COOKIE_NAME: Final = "manus_csrf"
_FALLBACK_STORE = InMemoryRefreshTokenStore()
router = APIRouter(prefix="/v1/auth", tags=["auth"])


class RefreshRequest(BaseModel):
    """Optional JSON payload for non-cookie API refresh clients."""

    model_config = ConfigDict(extra="forbid")
    refresh_token: str | None = None


def get_refresh_store(redis: Annotated[Any, Depends(get_redis)]) -> RefreshTokenStore:
    """Return Redis-backed refresh store when configured, else fallback."""
    return RedisRefreshTokenStore(redis) if redis is not None else _FALLBACK_STORE


def get_auth_service(
    settings: Annotated[Settings, Depends(get_app_settings)],
    refresh_store: Annotated[RefreshTokenStore, Depends(get_refresh_store)],
) -> AuthService:
    """Build `AuthService` with configured settings and refresh store."""
    return AuthService(settings, refresh_store=refresh_store)


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
UowDep = Annotated[UnitOfWork, Depends(get_uow)]
AuthSvcDep = Annotated[AuthService, Depends(get_auth_service)]
PrincipalDep = Annotated[AuthPrincipal, Depends(require_auth)]


def _ip(req: Request) -> str | None:
    fwd = req.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
    return fwd or (req.client.host if req.client else None)


def _ck(cfg: Settings) -> dict[str, Any]:
    envs = ("production", "prod", "staging")
    sec = cfg.app_env.lower() in envs or cfg.web_base_url.startswith("https://")
    return {"httponly": True, "samesite": "lax", "secure": sec, "path": "/"}


def _origin(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme.lower()}://{p.netloc.lower()}" if p.scheme and p.netloc else ""


def verify_csrf_request(request: Request, settings: Settings) -> None:
    """Reject cross-origin cookie mutations or mismatched X-CSRF-Token headers."""
    bases = (_origin(settings.web_base_url), _origin(settings.api_base_url))
    allowed = {o for o in bases if o}
    origin = request.headers.get("origin", "").strip()
    referer = request.headers.get("referer", "").strip()
    if origin and _origin(origin) not in allowed:
        raise AppError(ErrorCode.AUTH_FORBIDDEN, "Cross-origin request blocked.")
    if not origin and referer and _origin(referer) not in allowed:
        raise AppError(ErrorCode.AUTH_FORBIDDEN, "Cross-origin referer blocked.")
    c_tok = request.cookies.get(CSRF_COOKIE_NAME, "").strip()
    h_tok = request.headers.get("x-csrf-token", "").strip()
    if c_tok and h_tok and not hmac.compare_digest(c_tok, h_tok):
        raise AppError(ErrorCode.AUTH_FORBIDDEN, "CSRF token header mismatch.")


def _apply_cookies(resp: Response, cfg: Settings, tokens: TokenPair | None) -> None:
    kw = _ck(cfg)
    if tokens is None:
        names = (ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME, SESSION_COOKIE_NAME)
        for name in (*names, OAUTH_STATE_COOKIE_NAME):
            resp.delete_cookie(name, **kw)
        return
    resp.set_cookie(
        ACCESS_COOKIE_NAME, tokens.access_token, max_age=tokens.expires_in, **kw
    )
    resp.set_cookie(
        REFRESH_COOKIE_NAME,
        tokens.refresh_token,
        max_age=tokens.refresh_expires_in,
        **kw,
    )
    resp.set_cookie(SESSION_COOKIE_NAME, "1", max_age=tokens.refresh_expires_in, **kw)


@router.get("/oauth/{provider}/start", response_model=None)
@router.get("/oauth/{provider}/authorize", response_model=None)
async def oauth_start(
    provider: OAuthProvider,
    request: Request,
    response: Response,
    settings: SettingsDep,
    service: AuthSvcDep,
    code_challenge: Annotated[str | None, Query()] = None,
    state: Annotated[str | None, Query()] = None,
    next_path: Annotated[str, Query(alias="next")] = "/tasks",
    redirect: Annotated[bool | None, Query()] = None,
) -> dict[str, str] | RedirectResponse:
    """Start OAuth2 PKCE flow and bind signed CSRF state cookie."""
    res = service.start_oauth(
        provider, code_challenge=code_challenge, state=state, next_path=next_path
    )
    is_authz = request.url.path.endswith("/authorize")
    do_redir = redirect if redirect is not None else is_authz
    target: Response = (
        RedirectResponse(url=res["authorization_url"], status_code=302)
        if do_redir
        else response
    )
    target.set_cookie(
        OAUTH_STATE_COOKIE_NAME, res["state"], max_age=600, **_ck(settings)
    )
    if isinstance(target, RedirectResponse):
        return target
    return {"authorization_url": res["authorization_url"], "state": res["state"]}


@router.post("/oauth/{provider}/callback", response_model=AuthTokenResponse)
async def oauth_callback(
    provider: OAuthProvider,
    payload: OAuthCallbackRequest,
    request: Request,
    response: Response,
    settings: SettingsDep,
    uow: UowDep,
    service: AuthSvcDep,
) -> AuthTokenResponse:
    """Verify CSRF state, exchange PKCE code, upsert user, set cookies."""
    expected = request.cookies.get(OAUTH_STATE_COOKIE_NAME)
    res = await service.handle_oauth_callback(
        uow,
        provider=provider,
        payload=payload,
        expected_state=expected,
        ip=_ip(request),
    )
    response.delete_cookie(OAUTH_STATE_COOKIE_NAME, **_ck(settings))
    _apply_cookies(response, settings, res.tokens)
    return res.tokens.to_api_response()


@router.post("/refresh", response_model=AuthTokenResponse)
async def refresh_tokens(
    request: Request,
    response: Response,
    settings: SettingsDep,
    uow: UowDep,
    service: AuthSvcDep,
    payload: Annotated[RefreshRequest | None, Body()] = None,
) -> AuthTokenResponse:
    """Rotate refresh token cookie/body and revoke family on reuse."""
    verify_csrf_request(request, settings)
    cookie_rt = request.cookies.get(REFRESH_COOKIE_NAME)
    raw_rt = cookie_rt or (payload.refresh_token if payload else None) or ""
    res = await service.refresh_session(uow, refresh_token=raw_rt, ip=_ip(request))
    _apply_cookies(response, settings, res.tokens)
    return res.tokens.to_api_response()


@router.post("/logout", response_model=OkResponse)
async def logout(
    request: Request,
    response: Response,
    settings: SettingsDep,
    uow: UowDep,
    service: AuthSvcDep,
    payload: Annotated[RefreshRequest | None, Body()] = None,
) -> OkResponse:
    """Revoke refresh token family + access JTI and clear session cookies."""
    verify_csrf_request(request, settings)
    rt = request.cookies.get(REFRESH_COOKIE_NAME) or (
        payload.refresh_token if payload else None
    )
    at: str | None = None
    try:
        creds = extract_credentials(request.headers, request.cookies)
        at = creds[1] if creds and creds[0] == "jwt" else None
    except AppError:
        at = None
    await service.logout(uow, refresh_token=rt, access_token=at, ip=_ip(request))
    _apply_cookies(response, settings, None)
    return OkResponse(ok=True)


@router.get("/me", response_model=UserProfileResponse)
async def get_auth_me(principal: PrincipalDep, uow: UowDep) -> UserProfileResponse:
    """Return profile of currently authenticated user."""
    user = await uow.users.get(principal.user_id)
    if user is None or not user.is_active:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "User not found or inactive.")
    return user_to_profile(user)
