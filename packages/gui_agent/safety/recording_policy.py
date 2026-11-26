"""Consent and retention policy enforcement for GUI screenshots and recordings."""

from __future__ import annotations

from datetime import datetime, timedelta

from packages.contracts.common import utc_now
from packages.contracts.gui import GuiRecordingPolicy


class RecordingPolicyManager:
    """Enforces user consent, masking, and retention bounds for GUI recordings."""

    def __init__(self, default_policy: GuiRecordingPolicy | None = None) -> None:
        self._default_policy = default_policy or GuiRecordingPolicy()
        self._session_policies: dict[str, GuiRecordingPolicy] = {}
        self._stored_artifacts: dict[str, list[tuple[str, datetime]]] = {}

    def set_policy(self, session_id: str, policy: GuiRecordingPolicy) -> None:
        """Bind a recording policy to a specific GUI session."""
        self._session_policies[session_id] = policy

    def get_policy(self, session_id: str) -> GuiRecordingPolicy:
        """Return the active recording policy for a session."""
        return self._session_policies.get(session_id, self._default_policy)

    def can_record(self, session_id: str) -> bool:
        """Return True only when explicit recording consent is granted."""
        policy = self.get_policy(session_id)
        return policy.consent_granted and policy.retention_days > 0

    def should_mask(self, session_id: str) -> bool:
        """Return True when sensitive regions must be masked before storage."""
        return self.get_policy(session_id).mask_sensitive_regions

    def register_artifact(
        self,
        session_id: str,
        artifact_key: str,
        *,
        masked: bool,
        created_at: datetime | None = None,
    ) -> str | None:
        """Record an artifact key only if consent is granted and masking rules are met.

        Returns None without storing anything when recording is disabled.
        """
        if not self.can_record(session_id):
            return None
        if self.should_mask(session_id) and not masked:
            raise ValueError("Unmasked artifact cannot be stored under masking policy")
        ts = created_at or utc_now()
        self._stored_artifacts.setdefault(session_id, []).append((artifact_key, ts))
        return artifact_key

    def list_artifacts(self, session_id: str) -> tuple[str, ...]:
        """Return all currently retained artifact keys for a session."""
        return tuple(key for key, _ in self._stored_artifacts.get(session_id, ()))

    def prune_expired(
        self, session_id: str, *, now: datetime | None = None
    ) -> tuple[str, ...]:
        """Remove and return artifact keys that exceeded their retention window."""
        policy = self.get_policy(session_id)
        current = now or utc_now()
        cutoff = current - timedelta(days=policy.retention_days)
        items = self._stored_artifacts.get(session_id, [])
        kept: list[tuple[str, datetime]] = []
        pruned: list[str] = []
        for key, created_at in items:
            if created_at < cutoff:
                pruned.append(key)
            else:
                kept.append((key, created_at))
        self._stored_artifacts[session_id] = kept
        return tuple(pruned)
