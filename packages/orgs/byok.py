"""Bring-Your-Own-Key (BYOK) encrypted LLM credential vault for organizations.

Callers: packages/llm/proxy_auth.py, org settings API, and unit tests.
Constraints: Keys encrypted at rest, redacted in repr, never in sandbox; <= 280 LOC.
"""

from __future__ import annotations

import base64
import hashlib
from dataclasses import dataclass

from cryptography.fernet import Fernet, InvalidToken

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Permission
from packages.orgs.rbac import require_permission


def _derive_fernet_key(master_secret: str) -> bytes:
    digest = hashlib.sha256(master_secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


@dataclass(frozen=True, slots=True)
class ByokCredential:
    """Encrypted organization LLM API key metadata (never exposes plaintext in repr)."""

    org_id: str
    provider: str
    key_prefix: str
    ciphertext: bytes

    def __repr__(self) -> str:
        return (
            f"ByokCredential(org_id={self.org_id!r}, "
            f"provider={self.provider!r}, key_prefix={self.key_prefix!r})"
        )


class ByokVault:
    """Encrypts, stores, and resolves per-org LLM API keys for server-side proxy use."""

    def __init__(self, master_secret: str) -> None:
        if not master_secret:
            raise ValueError("master_secret must be non-empty")
        self._fernet = Fernet(_derive_fernet_key(master_secret))
        self._store: dict[tuple[str, str], ByokCredential] = {}

    def set_key(
        self,
        actor: Member,
        provider: str,
        api_key: str,
    ) -> ByokCredential:
        """Encrypt and store an organization's LLM API key."""
        require_permission(actor, Permission.org_manage)
        cleaned = api_key.strip()
        if len(cleaned) < 8:
            raise AppError(ErrorCode.VALIDATION_ERROR, "API key is too short")
        norm_provider = provider.strip().lower()
        prefix = f"{cleaned[:4]}...{cleaned[-2:]}"
        token = self._fernet.encrypt(cleaned.encode("utf-8"))
        cred = ByokCredential(
            org_id=actor.org_id,
            provider=norm_provider,
            key_prefix=prefix,
            ciphertext=token,
        )
        self._store[(actor.org_id, norm_provider)] = cred
        return cred

    def get_decrypted_key(self, org_id: str, provider: str) -> str | None:
        """Decrypt key for server-side LLM proxy use only (never expose to sandbox)."""
        cred = self._store.get((org_id, provider.strip().lower()))
        if cred is None:
            return None
        try:
            return self._fernet.decrypt(cred.ciphertext).decode("utf-8")
        except InvalidToken as exc:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Stored BYOK credential could not be decrypted",
            ) from exc

    def delete_key(self, actor: Member, provider: str) -> None:
        """Remove a stored BYOK credential."""
        require_permission(actor, Permission.org_manage)
        self._store.pop((actor.org_id, provider.strip().lower()), None)


__all__ = ["ByokCredential", "ByokVault"]
