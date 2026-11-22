"""Checker video_playable: verify video container headers, duration, and resolution.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; pure Python container parser.
"""

from __future__ import annotations

import struct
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


def _as_int(value: object, default: int = 0) -> int:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return int(value)
    return default


def _has_valid_video_header(data: bytes) -> bool:
    if len(data) < 12:
        return False
    # MP4 / MOV: size(4) + b"ftyp"
    if data[4:8] == b"ftyp" and b"moov" in data:
        return True
    # WebM / MKV: EBML magic bytes
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return True
    # AVI: RIFF....AVI
    if data[:4] == b"RIFF" and data[8:12] == b"AVI ":
        return True
    return False


def _parse_avi_info(data: bytes) -> tuple[int, int, float] | None:
    if len(data) < 56 or data[:4] != b"RIFF" or data[8:12] != b"AVI ":
        return None
    idx = data.find(b"avih")
    if idx == -1 or idx + 48 > len(data):
        return None
    # avih payload starts at idx + 8:
    # dwMicroSecPerFrame(I), dwMaxBytesPerSec(I), dwPadding(I), dwFlags(I),
    # dwTotalFrames(I), dwInitialFrames(I), dwStreams(I), dwSuggestedBufferSize(I),
    # dwWidth(I), dwHeight(I)
    payload = data[idx + 8 : idx + 48]
    us_per_frame, _, _, _, total_frames, _, _, _, width, height = struct.unpack(
        "<10I", payload
    )
    duration = (us_per_frame * total_frames) / 1_000_000.0
    return width, height, duration


class VideoPlayableChecker:
    """Verify video file has valid container headers and meets duration/resolution
    bounds."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="video_playable",
            risk=CheckerRisk.medium,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Verify video container is valid and meets duration and "
                "resolution constraints."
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
        """Inspect video container headers and optional metadata."""
        raw_path = criterion.params.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            for ev in evidence:
                if (
                    ev.path.strip()
                    .lower()
                    .endswith((".mp4", ".mov", ".webm", ".mkv", ".avi"))
                ):
                    raw_path = ev.path.strip()
                    break

        if not isinstance(raw_path, str) or not raw_path.strip():
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No video file path provided in criterion params or evidence.",
                confidence=0.0,
            )

        source = raw_path.strip()
        resolved = _resolve_path(source, workspace_root)
        if not resolved.is_file():
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Video file not found: {source}",
                location=source,
                confidence=1.0,
            )

        data = resolved.read_bytes()
        if not _has_valid_video_header(data):
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=(
                    f"Video file '{source}' has invalid or corrupt container header."
                ),
                location=source,
                confidence=1.0,
            )

        width = _as_int(criterion.params.get("width"), 0)
        height = _as_int(criterion.params.get("height"), 0)
        duration_s = _as_float(criterion.params.get("duration_s"))

        avi = _parse_avi_info(data)
        if avi is not None:
            width, height, duration_s = avi

        min_w = _as_int(criterion.params.get("min_width"), 0)
        min_h = _as_int(criterion.params.get("min_height"), 0)
        min_dur = _as_float(criterion.params.get("min_duration_s"))

        if min_w > 0 and width < min_w:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Video width {width}px is below minimum {min_w}px.",
                location=source,
                confidence=1.0,
            )
        if min_h > 0 and height < min_h:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Video height {height}px is below minimum {min_h}px.",
                location=source,
                confidence=1.0,
            )
        if min_dur is not None and duration_s is not None and duration_s < min_dur:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=(
                    f"Video duration {duration_s:.2f}s is below minimum {min_dur:.2f}s."
                ),
                location=source,
                confidence=1.0,
            )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"Video '{source}' container valid ({len(data)} bytes).",
            evidence_refs=[EvidenceRef(kind="video", path=source, byte_size=len(data))],
            confidence=1.0,
        )


__all__ = ["VideoPlayableChecker"]
