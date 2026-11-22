"""Checker audio_duration: verify audio duration and non-silence for WAV/audio files.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

import struct
import wave
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


def _as_float(value: object, default: float | None = None) -> float | None:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return default


def _inspect_wav(path: Path) -> tuple[float, int]:
    with wave.open(str(path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        sampwidth = wf.getsampwidth()
        duration = frames / float(rate) if rate > 0 else 0.0
        raw_frames = wf.readframes(min(frames, rate * 10))
        peak = 0
        if sampwidth == 2 and len(raw_frames) >= 2:
            count = len(raw_frames) // 2
            samples = struct.unpack(f"<{count}h", raw_frames[: count * 2])
            peak = max((abs(s) for s in samples), default=0)
        elif sampwidth == 1 and raw_frames:
            peak = max((abs(b - 128) for b in raw_frames), default=0)
        elif raw_frames:
            peak = 1 if any(b != 0 for b in raw_frames) else 0
        return duration, peak


class AudioDurationChecker:
    """Verify audio file duration bounds and reject all-silence WAV files."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="audio_duration",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Verify audio duration matches constraints and file is not silent."
            ),
        )

    @property
    def meta(self) -> CheckerMeta:
        """Return immutable metadata for this checker."""
        return self._meta

    async def check(
        self,
        criterion: CriteriaItem,
        evidence: Sequence[EvidenceRef],
        workspace_root: Path | None = None,
    ) -> CheckResult:
        """Inspect WAV audio file or recorded duration metadata."""
        min_dur = _as_float(criterion.params.get("min_duration_s"), 0.1) or 0.1
        max_dur = _as_float(criterion.params.get("max_duration_s"))
        reject_silence = bool(criterion.params.get("reject_silence", True))

        duration_s = _as_float(criterion.params.get("duration_s"))
        peak: int | None = None
        source = "audio"

        raw_path = criterion.params.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            for ev in evidence:
                if ev.path.strip().lower().endswith((".wav", ".mp3", ".m4a", ".ogg")):
                    raw_path = ev.path.strip()
                    break

        if isinstance(raw_path, str) and raw_path.strip():
            source = raw_path.strip()
            resolved = _resolve_path(source, workspace_root)
            if not resolved.is_file():
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"Audio file not found: {source}",
                    location=source,
                    confidence=1.0,
                )
            if source.lower().endswith(".wav"):
                try:
                    duration_s, peak = _inspect_wav(resolved)
                except Exception as exc:
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=f"Invalid WAV file '{source}': {exc}",
                        location=source,
                        confidence=1.0,
                    )

        if duration_s is None:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No WAV file or audio duration metadata provided.",
                confidence=0.0,
            )

        if duration_s < min_dur:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=(
                    f"Audio duration {duration_s:.2f}s is below minimum {min_dur:.2f}s."
                ),
                location=source,
                confidence=1.0,
            )
        if max_dur is not None and duration_s > max_dur:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=(
                    f"Audio duration {duration_s:.2f}s exceeds maximum {max_dur:.2f}s."
                ),
                location=source,
                confidence=1.0,
            )
        if reject_silence and peak is not None and peak == 0:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=(
                    f"Audio file '{source}' is completely silent (peak amplitude = 0)."
                ),
                location=source,
                confidence=1.0,
            )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"Audio '{source}' valid (duration={duration_s:.2f}s).",
            evidence_refs=[EvidenceRef(kind="audio", path=source)],
            confidence=1.0,
        )


__all__ = ["AudioDurationChecker"]
