"""Short-lived token-authenticated VNC/RDP proxy for web viewport streaming."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from packages.contracts.common import UtcDateTime, utc_now
from packages.contracts.errors import AppError, ErrorCode


class ProxyProtocol(StrEnum):
    """Supported remote desktop streaming protocols."""

    vnc = "vnc"
    novnc = "novnc"
    rdp = "rdp"


class RemoteDesktopToken(BaseModel):
    """Short-lived token authorizing a web client to view/control a GUI session."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    token: str
    session_id: str
    protocol: ProxyProtocol
    target_host: str
    target_port: int
    expires_at: UtcDateTime


class ProxyConnection(BaseModel):
    """Validated upstream endpoint details for an active proxy session."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: str
    protocol: ProxyProtocol
    upstream_url: str


class RemoteDesktopProxy:
    """Issues and validates short-lived tokens for VNC/noVNC/RDP web proxying."""

    def __init__(self, default_ttl_seconds: int = 120) -> None:
        self._default_ttl = timedelta(seconds=default_ttl_seconds)
        self._tokens: dict[str, RemoteDesktopToken] = {}

    def issue_token(
        self,
        session_id: str,
        *,
        protocol: ProxyProtocol = ProxyProtocol.novnc,
        target_host: str = "127.0.0.1",
        target_port: int = 6080,
        ttl_seconds: int | None = None,
        now: datetime | None = None,
    ) -> RemoteDesktopToken:
        """Mint a short-lived token bound to a session and remote desktop endpoint."""
        issued_at = now or utc_now()
        ttl = (
            timedelta(seconds=ttl_seconds)
            if ttl_seconds is not None
            else self._default_ttl
        )
        token_value = secrets.token_urlsafe(24)
        record = RemoteDesktopToken(
            token=token_value,
            session_id=session_id,
            protocol=protocol,
            target_host=target_host,
            target_port=target_port,
            expires_at=issued_at + ttl,
        )
        self._tokens[token_value] = record
        return record

    def connect(self, token: str, *, now: datetime | None = None) -> ProxyConnection:
        """Validate a token and return the upstream connection target."""
        record = self._tokens.get(token)
        if record is None:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED,
                "Invalid or revoked remote desktop token",
            )
        current = now or utc_now()
        if current >= record.expires_at:
            self._tokens.pop(token, None)
            raise AppError(
                ErrorCode.AUTH_TOKEN_EXPIRED,
                "Remote desktop token has expired",
            )
        return ProxyConnection(
            session_id=record.session_id,
            protocol=record.protocol,
            upstream_url=f"{record.protocol.value}://{record.target_host}:{record.target_port}",
        )

    def revoke(self, token: str) -> bool:
        """Revoke an existing token immediately."""
        return self._tokens.pop(token, None) is not None
