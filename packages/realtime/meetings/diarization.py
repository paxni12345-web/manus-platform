"""Speaker diarization helper normalizing speaker labels and merging adjacent turns."""

from __future__ import annotations

from packages.contracts.realtime import TranscriptSegment


class SpeakerDiarizer:
    """Normalizes speaker IDs and merges contiguous segments by the same speaker."""

    def __init__(self, speaker_map: dict[str, str] | None = None) -> None:
        self._speaker_map: dict[str, str] = dict(speaker_map or {})
        self._auto_counter = 0

    def resolve_speaker(self, raw_speaker: str) -> str:
        """Map a raw speaker ID to a consistent display label."""
        if raw_speaker in self._speaker_map:
            return self._speaker_map[raw_speaker]
        self._auto_counter += 1
        label = f"Speaker {self._auto_counter}"
        self._speaker_map[raw_speaker] = label
        return label

    def merge_turns(self, segments: list[TranscriptSegment]) -> list[TranscriptSegment]:
        """Merge consecutive segments from the same speaker into single turns."""
        if not segments:
            return []
        ordered = sorted(segments, key=lambda s: (s.start_ms, s.end_ms))
        merged: list[TranscriptSegment] = []
        for seg in ordered:
            speaker = self.resolve_speaker(seg.speaker)
            if merged and merged[-1].speaker == speaker:
                prev = merged[-1]
                merged[-1] = prev.model_copy(
                    update={
                        "end_ms": max(prev.end_ms, seg.end_ms),
                        "text": f"{prev.text} {seg.text}".strip(),
                    }
                )
            else:
                merged.append(seg.model_copy(update={"speaker": speaker}))
        return merged
