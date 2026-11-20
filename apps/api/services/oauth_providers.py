"""Google and GitHub OAuth2 PKCE + CSRF state provider client.

Generates S256 PKCE pairs, signs/verifies HMAC CSRF state tokens, builds
authorization URLs, and exchanges codes for verified user identities.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from contextlib import nullcontext
from typing import Any, Final
from urllib.parse import urlencode

import httpx
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from packages.config.settings import Settings
from packages.contracts.api import OAuthProvider
from packages.contracts.errors import AppError, ErrorCode

_OAUTH_META: Final[dict[OAuthProvider, dict[str, str]]] = {
    "google": {
        "auth": "https://accounts.google.com/o/oauth2/v2/auth",
        "token": "https://oauth2.googleapis.com/token",  # noqa: S105
        "userinfo": "https://openidconnect.googleapis.com/v1/userinfo",
        "scope": "openid email profile",
    },
    "github": {
        "auth": "https://github.com/login/oauth/authorize",
        "token": "https://github.com/login/oauth/access_token",  # noqa: S105
        "userinfo": "https://api.github.com/user",
        "emails": "https://api.github.com/user/emails",
        "scope": "read:user user:email",
    },
}
_VERIFIER_RE: Final = re.compile(r"^[A-Za-z0-9._~-]{43,128}$")


class PKCEPair(BaseModel):
    """RFC 7636 S256 PKCE verifier/challenge pair with random CSRF state."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    code_verifier: str
    code_challenge: str
    code_challenge_method: str = "S256"
    state: str


class OAuthUserInfo(BaseModel):
    """Normalized verified identity returned by Google or GitHub OAuth."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    provider: OAuthProvider
    subject: str = Field(min_length=1)
    email: EmailStr
    email_verified: bool = True
    name: str = Field(min_length=1, max_length=120)
    avatar_url: str | None = None


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _hmac_sig(secret: str, body: str) -> str:
    digest = hmac.new(secret.encode(), body.encode("ascii"), hashlib.sha256).digest()
    return _b64u(digest)


def compute_s256_challenge(code_verifier: str) -> str:
    """Validate verifier per RFC 7636 and compute S256 PKCE challenge."""
    if not _VERIFIER_RE.fullmatch(code_verifier):
        raise AppError(ErrorCode.VALIDATION_ERROR, "Invalid PKCE code_verifier.")
    return _b64u(hashlib.sha256(code_verifier.encode("ascii")).digest())


def _unauth(msg: str) -> AppError:
    return AppError(ErrorCode.AUTH_UNAUTHORIZED, msg)


def create_pkce_pair() -> PKCEPair:
    """Create a fresh PKCE S256 pair and random CSRF state."""
    v = _b64u(secrets.token_bytes(48))
    c, s = compute_s256_challenge(v), _b64u(secrets.token_bytes(24))
    return PKCEPair(code_verifier=v, code_challenge=c, state=s)


def sign_oauth_state(
    *,
    provider: OAuthProvider,
    secret: str,
    nonce: str | None = None,
    next_path: str = "/tasks",
    ttl_seconds: int = 600,
    now: int | None = None,
) -> str:
    """Create an HMAC-SHA256 signed OAuth CSRF state token."""
    ts = int(time.time()) if now is None else now
    ok = next_path.startswith("/") and not next_path.startswith("//")
    exp, tok = ts + max(30, ttl_seconds), nonce or _b64u(secrets.token_bytes(16))
    p = {"p": provider, "n": tok, "next": next_path if ok else "/tasks", "exp": exp}
    body = _b64u(json.dumps(p, separators=(",", ":"), sort_keys=True).encode())
    return f"{body}.{_hmac_sig(secret, body)}"


def verify_oauth_state(
    state: str,
    *,
    expected_provider: OAuthProvider,
    secret: str,
    expected_state: str | None = None,
    now: int | None = None,
) -> dict[str, Any]:
    """Verify OAuth CSRF state equality and/or HMAC signature + provider."""
    if not state or not state.strip():
        raise _unauth("Missing OAuth CSRF state.")
    if expected_state is not None and not hmac.compare_digest(state, expected_state):
        raise _unauth("OAuth CSRF state mismatch.")
    if "." not in state:
        if expected_state is not None:
            return {"p": expected_provider, "n": state, "next": "/tasks"}
        raise _unauth("Unsigned OAuth state rejected.")
    body, sig = state.split(".", 1)
    if not hmac.compare_digest(sig, _hmac_sig(secret, body)):
        raise _unauth("Invalid OAuth state signature.")
    try:
        raw = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        parsed: dict[str, Any] = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        raise _unauth("Malformed OAuth state.") from exc
    ts = int(time.time()) if now is None else now
    if parsed.get("p") != expected_provider or ts > int(parsed.get("exp", 0)):
        raise _unauth("OAuth state invalid or expired.")
    return parsed


class OAuthProviderClient:
    """Async OAuth2 PKCE client supporting Google and GitHub."""

    def __init__(
        self, settings: Settings, *, http_client: httpx.AsyncClient | None = None
    ) -> None:
        self._cfg, self._http = settings, http_client

    def _creds(self, provider: OAuthProvider) -> tuple[str, str]:
        a = self._cfg.auth
        cid = getattr(a, f"oauth_{provider}_client_id")
        sec = getattr(a, f"oauth_{provider}_client_secret")
        secret = sec.get_secret_value() if sec is not None else ""
        if not cid or not secret:
            raise AppError(
                ErrorCode.INTERNAL_ERROR, f"OAuth '{provider}' unconfigured."
            )
        return str(cid), secret

    def _cb(self, provider: OAuthProvider, redir: str | None) -> str:
        return redir or f"{self._cfg.web_base_url.rstrip('/')}/callback/{provider}"

    def build_authorization_url(
        self,
        provider: OAuthProvider,
        *,
        state: str,
        code_challenge: str,
        redirect_uri: str | None = None,
    ) -> str:
        """Construct provider authorization URL with PKCE S256 and CSRF state."""
        cid, _ = self._creds(provider)
        cb, m = self._cb(provider, redirect_uri), _OAUTH_META[provider]
        q = {"client_id": cid, "redirect_uri": cb, "response_type": "code"}
        q.update({"state": state, "code_challenge": code_challenge})
        q.update({"code_challenge_method": "S256", "scope": m["scope"]})
        if provider == "google":
            q.update({"access_type": "offline", "prompt": "consent"})
        return f"{m['auth']}?{urlencode(q)}"

    async def exchange_code(
        self,
        *,
        provider: OAuthProvider,
        code: str,
        code_verifier: str,
        redirect_uri: str | None = None,
    ) -> OAuthUserInfo:
        """Exchange authorization code + PKCE verifier for verified user info."""
        if not code or not code.strip():
            raise AppError(ErrorCode.VALIDATION_ERROR, "Authorization code required.")
        compute_s256_challenge(code_verifier)
        cid, csec = self._creds(provider)
        m, accept = _OAUTH_META[provider], {"Accept": "application/json"}
        form = {"client_id": cid, "client_secret": csec, "code": code}
        form["code_verifier"] = code_verifier
        form["redirect_uri"] = self._cb(provider, redirect_uri)
        form["grant_type"] = "authorization_code"
        ctx = nullcontext(self._http) if self._http else httpx.AsyncClient(timeout=10.0)
        async with ctx as client:
            res = await client.post(m["token"], data=form, headers=accept)
            tdata = res.json() if res.status_code < 400 else {}
            if not (tok := str(tdata.get("access_token") or "")):
                raise _unauth(f"{provider} token exchange failed.")
            hdrs = {"Authorization": f"Bearer {tok}", **accept}
            prof = await client.get(m["userinfo"], headers=hdrs)
            if prof.status_code >= 400:
                raise _unauth(f"Failed to fetch {provider} profile.")
            return await _extract_profile(client, provider, hdrs, prof.json())


async def _extract_profile(
    client: httpx.AsyncClient, p: OAuthProvider, hdrs: dict[str, str], d: dict[str, Any]
) -> OAuthUserInfo:
    if p == "google":
        sub, email, av = str(d.get("sub") or ""), d.get("email"), d.get("picture")
        ok = d.get("email_verified") is True and bool(email)
        raw_name = d.get("name")
    else:
        sub, av = str(d.get("id") or ""), d.get("avatar_url")
        er = await client.get(_OAUTH_META["github"]["emails"], headers=hdrs)
        raw_emails = er.json() if er.status_code < 400 else []
        email = _pick_email(raw_emails, d.get("email"))
        ok, raw_name = bool(email), d.get("name") or d.get("login")
    if not sub or not ok or not email:
        raise _unauth(f"{p} lacks verified email.")
    nm, em = str(raw_name or str(email).split("@", 1)[0])[:120], str(email)
    u = str(av) if av else None
    return OAuthUserInfo(provider=p, subject=sub, email=em, name=nm, avatar_url=u)


def _pick_email(payload: Any, fallback: Any) -> str | None:
    if isinstance(payload, list) and payload:
        rows = [e for e in payload if isinstance(e, dict) and e.get("verified")]
        pri = next((e.get("email") for e in rows if e.get("primary")), None)
        first = next((e.get("email") for e in rows if e.get("email")), None)
        return str(em) if (em := pri or first) else None
    return fallback if isinstance(fallback, str) and "@" in fallback else None
