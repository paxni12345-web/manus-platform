"""Voice recording consent management enforcing explicit opt-in and announcement."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.realtime import RecordingConsentStatus


@dataclass(frozen=True, slots=True)
class OrgConsentPolicy:
    """Organization policy governing audio recording and disclosure."""

    require_recording_consent: bool = True
    require_announcement: bool = True
    allow_recording: bool = True


@dataclass(slots=True)
class ConsentState:
    """Per-session recording consent state (defaults to denied)."""

    status: RecordingConsentStatus = RecordingConsentStatus.denied
    announced: bool = False
    proof_ref: str | None = None


class VoiceConsentManager:
    """Enforces Rule #17: zero recording without explicit consent and announcement."""

    def grant(self, state: ConsentState, proof_ref: str) -> ConsentState:
        """Record explicit consent with a non-empty proof reference."""
        if not proof_ref.strip():
            raise ValueError("proof_ref must be non-empty when granting consent")
        state.status = RecordingConsentStatus.granted
        state.proof_ref = proof_ref
        return state

    def revoke(self, state: ConsentState) -> ConsentState:
        """Revoke recording consent immediately."""
        state.status = RecordingConsentStatus.revoked
        return state

    def mark_announced(self, state: ConsentState) -> ConsentState:
        """Mark that the recording/AI disclosure announcement has been delivered."""
        state.announced = True
        return state

    def can_record(
        self, state: ConsentState, policy: OrgConsentPolicy | None = None
    ) -> bool:
        """Return True ONLY when policy allows, consent is granted, and announced."""
        pol = policy or OrgConsentPolicy()
        if not pol.allow_recording:
            return False
        if (
            pol.require_recording_consent
            and state.status != RecordingConsentStatus.granted
        ):
            return False
        if pol.require_announcement and not state.announced:
            return False
        return True

    def require_recording_allowed(
        self, state: ConsentState, policy: OrgConsentPolicy | None = None
    ) -> None:
        """Raise PermissionError if recording is not permitted."""
        if not self.can_record(state, policy):
            raise PermissionError(
                "Recording blocked: explicit consent and announcement are required"
            )
