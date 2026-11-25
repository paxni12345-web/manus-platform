"""LiveKit room and short-lived access token adapter."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LiveKitConfig:
    """LiveKit server configuration and strict short-TTL token limits."""

    url: str = "wss://livekit.internal"
    api_key: str = "lk_key"
    api_secret: str = ""
    default_ttl_seconds: int = 300
    max_ttl_seconds: int = 900


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


class LiveKitAdapter:
    """Issues short-lived LiveKit JWT tokens and tracks active rooms."""

    def __init__(self, config: LiveKitConfig | None = None) -> None:
        self.config = config or LiveKitConfig()
        self._rooms: set[str] = set()

    def ensure_room(self, room_name: str) -> str:
        """Create or return an existing LiveKit room."""
        if not room_name.strip():
            raise ValueError("room_name must be non-empty")
        self._rooms.add(room_name)
        return room_name

    def create_token(
        self,
        *,
        room_name: str,
        identity: str,
        ttl_seconds: int | None = None,
        can_publish: bool = True,
        can_subscribe: bool = True,
    ) -> str:
        """Mint a short-lived HS256 JWT for LiveKit room access."""
        ttl = self.config.default_ttl_seconds if ttl_seconds is None else ttl_seconds
        if ttl <= 0 or ttl > self.config.max_ttl_seconds:
            raise ValueError(
                f"Token TTL must be in (0, {self.config.max_ttl_seconds}], got {ttl}"
            )
        now = int(time.time())
        header = {"alg": "HS256", "typ": "JWT"}
        payload = {
            "iss": self.config.api_key,
            "sub": identity,
            "iat": now,
            "exp": now + ttl,
            "video": {
                "room": room_name,
                "roomJoin": True,
                "canPublish": can_publish,
                "canSubscribe": can_subscribe,
            },
        }
        signing_input = (
            _b64url(json.dumps(header, separators=(",", ":")).encode("utf-8"))
            + "."
            + _b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        )
        sig = hmac.new(
            self.config.api_secret.encode("utf-8"),
            signing_input.encode("ascii"),
            hashlib.sha256,
        ).digest()
        return f"{signing_input}.{_b64url(sig)}"

    def decode_token_claims(self, token: str) -> dict[str, object]:
        """Verify signature and return decoded JWT payload claims."""
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed JWT token")
        signing_input = f"{parts[0]}.{parts[1]}"
        expected_sig = _b64url(
            hmac.new(
                self.config.api_secret.encode("utf-8"),
                signing_input.encode("ascii"),
                hashlib.sha256,
            ).digest()
        )
        if not hmac.compare_digest(expected_sig, parts[2]):
            raise ValueError("Invalid token signature")
        padded = parts[1] + "=" * (-len(parts[1]) % 4)
        claims: dict[str, object] = json.loads(
            base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        )
        return claims
