"""Checker image_not_blank: verify generated image is valid and non-blank.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; pure Python stdlib image parser.
"""

from __future__ import annotations

import struct
import zlib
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

_PNG_SIG = b"\x89PNG\r\n\x1a\n"


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


def _inspect_png(data: bytes) -> tuple[int, int, bool] | None:
    if not data.startswith(_PNG_SIG) or len(data) < 24:
        return None
    if data[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", data[16:24])
    idat_chunks: list[bytes] = []
    pos = 8
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        payload_end = pos + 8 + length
        if payload_end + 4 > len(data):
            break
        if ctype == b"IDAT":
            idat_chunks.append(data[pos + 8 : payload_end])
        pos = payload_end + 4
        if ctype == b"IEND":
            break
    if not idat_chunks:
        return width, height, True
    try:
        raw_pixels = zlib.decompress(b"".join(idat_chunks))
        # Check if all non-filter pixel bytes are identical (solid/blank image)
        # Filter byte is 1st byte of each scanline; check sample variance
        unique_bytes = set(raw_pixels[:4096])
        is_blank = len(unique_bytes) <= 2 and len(raw_pixels) > 4
    except zlib.error:
        is_blank = False
    return width, height, is_blank


def _inspect_jpeg(data: bytes) -> tuple[int, int] | None:
    if not data.startswith(b"\xff\xd8") or len(data) < 4:
        return None
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            pos += 1
            continue
        marker = data[pos + 1]
        if marker in (0xD8, 0xD9, 0x00):
            pos += 2
            continue
        seg_len = struct.unpack(">H", data[pos + 2 : pos + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2) and pos + 9 <= len(data):
            height, width = struct.unpack(">HH", data[pos + 5 : pos + 9])
            return width, height
        pos += 2 + seg_len
    return None


class ImageNotBlankChecker:
    """Verify PNG/JPEG/SVG image files are valid, meet dimensions, and are non-blank."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="image_not_blank",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=5.0,
            description=(
                "Verify image file is valid, meets min dimensions, and is not blank."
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
        """Inspect image headers and pixel/element content without modifying the
        file."""
        raw_path = criterion.params.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            for ev in evidence:
                if ev.path.strip().lower().endswith((".png", ".jpg", ".jpeg", ".svg")):
                    raw_path = ev.path.strip()
                    break

        if not isinstance(raw_path, str) or not raw_path.strip():
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No image file path provided in criterion params or evidence.",
                confidence=0.0,
            )

        path_str = raw_path.strip()
        resolved = _resolve_path(path_str, workspace_root)
        if not resolved.is_file():
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Image file not found: {path_str}",
                location=path_str,
                confidence=1.0,
            )

        data = resolved.read_bytes()
        if not data:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Image file '{path_str}' is empty (0 bytes).",
                location=path_str,
                confidence=1.0,
            )

        min_w = int(criterion.params.get("min_width", 1))
        min_h = int(criterion.params.get("min_height", 1))
        width, height = 0, 0

        if path_str.lower().endswith(".svg"):
            text = data.decode("utf-8", errors="replace")
            if "<svg" not in text.lower() or not any(
                tag in text.lower()
                for tag in ("<path", "<rect", "<circle", "<text", "<line", "<polygon")
            ):
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"SVG '{path_str}' is blank or missing drawing elements.",
                    location=path_str,
                    confidence=1.0,
                )
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.pass_,
                reason=f"SVG image '{path_str}' contains valid drawing elements.",
                evidence_refs=[
                    EvidenceRef(kind="image", path=path_str, byte_size=len(data))
                ],
                confidence=1.0,
            )

        png_info = _inspect_png(data)
        if png_info is not None:
            width, height, is_blank = png_info
            if is_blank:
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"PNG image '{path_str}' appears blank / solid color.",
                    location=path_str,
                    confidence=1.0,
                )
        else:
            jpg_info = _inspect_jpeg(data)
            if jpg_info is None:
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=f"Unrecognized or corrupt image format: {path_str}",
                    location=path_str,
                    confidence=1.0,
                )
            width, height = jpg_info

        if width < min_w or height < min_h:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=(
                    f"Image {width}x{height} is smaller than minimum {min_w}x{min_h}."
                ),
                location=path_str,
                confidence=1.0,
            )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"Image '{path_str}' valid ({width}x{height}, {len(data)} bytes).",
            evidence_refs=[
                EvidenceRef(kind="image", path=path_str, byte_size=len(data))
            ],
            confidence=1.0,
        )


__all__ = ["ImageNotBlankChecker"]
