"""Video dubbing and translation enforcing Rule #17 voice-cloning consent policy."""

from __future__ import annotations

from dataclasses import dataclass

from packages.realtime.voice.clone_policy import VoiceClonePolicy, VoiceCloneProof


@dataclass(frozen=True, slots=True)
class DubbingRequest:
    """Request to dub/translate video audio into target_lang."""

    source_text: str
    target_lang: str
    clone_owner_user_id: str | None = None
    clone_proof: VoiceCloneProof | None = None
    synthetic_voice: str = "th-TH-Standard-A"


@dataclass(frozen=True, slots=True)
class DubbingResult:
    """Result of a compliant video dubbing operation."""

    target_lang: str
    voice_used: str
    cloned: bool
    translated_text: str


class VideoDubbingService:
    """Translates and dubs video audio while blocking unauthorized voice cloning."""

    def __init__(self, clone_policy: VoiceClonePolicy | None = None) -> None:
        self._clone_policy = clone_policy or VoiceClonePolicy()

    def dub(self, request: DubbingRequest) -> DubbingResult:
        """Perform dubbing; reject voice cloning unless owner consent proof is valid."""
        if request.clone_owner_user_id is not None:
            self._clone_policy.validate_clone_request(
                request.clone_owner_user_id, request.clone_proof
            )
            return DubbingResult(
                target_lang=request.target_lang,
                voice_used=f"cloned:{request.clone_owner_user_id}",
                cloned=True,
                translated_text=request.source_text,
            )

        return DubbingResult(
            target_lang=request.target_lang,
            voice_used=request.synthetic_voice,
            cloned=False,
            translated_text=request.source_text,
        )
