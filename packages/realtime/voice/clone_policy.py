"""Voice cloning policy prohibiting impersonation without owner consent proof."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VoiceCloneProof:
    """Signed/verified proof of consent from the voice owner."""

    owner_user_id: str
    consent_token: str
    verified: bool = False
    scope: str = "voice_clone"


class VoiceClonePolicy:
    """Enforces Rule #17: reject voice cloning without verified owner consent proof."""

    def is_allowed(self, target_owner_id: str, proof: VoiceCloneProof | None) -> bool:
        """Return True only when proof is verified, scoped, and matches owner."""
        if proof is None:
            return False
        if not proof.verified:
            return False
        if proof.scope != "voice_clone":
            return False
        if not proof.consent_token.strip():
            return False
        if not target_owner_id.strip() or proof.owner_user_id != target_owner_id:
            return False
        return True

    def validate_clone_request(
        self, target_owner_id: str, proof: VoiceCloneProof | None
    ) -> None:
        """Raise PermissionError unless verified owner consent proof is provided."""
        if not self.is_allowed(target_owner_id, proof):
            raise PermissionError(
                "Voice cloning rejected: verified owner consent proof is required"
            )
