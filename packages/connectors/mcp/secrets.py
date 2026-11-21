"""Secret reference resolution for MCP servers using EnvelopeVault.

Callers: McpManager and transport setup.
Constraints: Never stores or logs raw secret values; validates env_refs key format.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from packages.connectors.errors import ConnectorError
from packages.connectors.vault import EncryptedEnvelope, EnvelopeVault
from packages.contracts.errors import ErrorCode

_ENV_KEY_RE: Final[re.Pattern[str]] = re.compile(r"^[A-Z][A-Z0-9_]{0,127}$")


class McpSecretResolver:
    """Resolves MCP server env_refs from encrypted EnvelopeVault entries."""

    def __init__(self, vault: EnvelopeVault) -> None:
        self._vault = vault
        self._envelopes: dict[tuple[str, str], EncryptedEnvelope] = {}

    def store_secret(self, *, owner_id: str, key: str, value: str) -> None:
        """Encrypt and store a secret value under (owner_id, key)."""
        self._validate_key_name(key)
        envelope = self._vault.encrypt({"value": value})
        self._envelopes[(owner_id, key)] = envelope

    def delete_secret(self, *, owner_id: str, key: str) -> bool:
        """Delete a stored secret reference for an owner."""
        return self._envelopes.pop((owner_id, key), None) is not None

    def resolve_env(
        self,
        env_refs: Sequence[str],
        *,
        owner_id: str,
    ) -> dict[str, str]:
        """Resolve a list of env_refs into a key->value dict for sandbox/headers."""
        resolved: dict[str, str] = {}
        for ref in env_refs:
            self._validate_key_name(ref)
            envelope = self._envelopes.get((owner_id, ref))
            if envelope is None:
                raise ConnectorError(
                    ErrorCode.CONNECTOR_AUTH_REQUIRED,
                    f"Missing secret for MCP env_ref {ref!r}",
                    retryable=False,
                    details={"env_ref": ref},
                )
            payload = self._vault.decrypt(envelope)
            val = payload.get("value")
            if not isinstance(val, str):
                raise ConnectorError(
                    ErrorCode.INTERNAL_ERROR,
                    f"Corrupt secret payload for env_ref {ref!r}",
                    retryable=False,
                )
            resolved[ref] = val
        return resolved

    def _validate_key_name(self, key: str) -> None:
        if "=" in key or not _ENV_KEY_RE.fullmatch(key):
            raise ConnectorError(
                ErrorCode.MCP_INVALID_CONFIG,
                f"Invalid MCP env_ref key name: {key!r}",
                retryable=False,
            )

    def __repr__(self) -> str:
        return f"McpSecretResolver(stored_count={len(self._envelopes)})"


def redact_env(env: dict[str, str]) -> dict[str, str]:
    """Return a copy of an env dict with all secret values masked."""
    return {k: "[REDACTED]" for k in env}


__all__ = ["McpSecretResolver", "redact_env"]
