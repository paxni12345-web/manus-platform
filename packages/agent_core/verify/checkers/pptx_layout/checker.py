"""Checker pptx_layout: verify PPTX slide count, text overflow, and color contrast.

Callers: BlindVerifier, CheckerRegistry, unit tests.
Constraints: Deterministic, offline-safe, read-only; zero runtime/app imports.
"""

from __future__ import annotations

import re
import zipfile
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

from lxml import etree  # type: ignore[import-untyped]

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.contracts.verify import (
    CheckerRisk,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    EvidenceRef,
)

_SLIDE_NAME_RE = re.compile(r"^ppt/slides/slide(\d+)\.xml$")
_NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
}


def _resolve_path(raw: str, workspace_root: Path | None) -> Path:
    candidate = Path(raw)
    if candidate.is_absolute() or workspace_root is None:
        return candidate
    return workspace_root / candidate


def _as_int(value: object, default: int | None = None) -> int | None:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return int(value)
    return default


def _hex_to_luminance(hex_rgb: str) -> float:
    cleaned = hex_rgb.strip().lstrip("#")
    if len(cleaned) != 6:
        return 0.5
    r, g, b = (int(cleaned[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def _lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _contrast_ratio(c1: str, c2: str) -> float:
    l1 = _hex_to_luminance(c1)
    l2 = _hex_to_luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _extract_slides_from_pptx(
    pptx_path: Path,
) -> list[tuple[int, str, str | None, str | None]]:
    slides: list[tuple[int, str, str | None, str | None]] = []
    with zipfile.ZipFile(pptx_path, "r") as zf:
        matched: list[tuple[int, str]] = []
        for name in zf.namelist():
            m = _SLIDE_NAME_RE.match(name)
            if m:
                matched.append((int(m.group(1)), name))
        matched.sort(key=lambda item: item[0])

        for slide_idx, member in matched:
            raw_xml = zf.read(member)
            root = etree.fromstring(raw_xml)
            texts = [
                el.text
                for el in root.xpath(".//a:t", namespaces=_NS)
                if isinstance(el, etree._Element) and el.text
            ]
            bg_vals = root.xpath(".//p:bg//a:srgbClr/@val", namespaces=_NS)
            fg_vals = root.xpath(".//a:rPr//a:srgbClr/@val", namespaces=_NS)
            bg = str(bg_vals[0]) if bg_vals else None
            fg = str(fg_vals[0]) if fg_vals else None
            slides.append((slide_idx, " ".join(texts), bg, fg))
    return slides


class PptxLayoutChecker:
    """Verify PPTX slide count, per-slide text overflow limits, and contrast ratio."""

    def __init__(self) -> None:
        self._meta = CheckerMeta(
            id="pptx_layout",
            risk=CheckerRisk.low,
            est_cost_usd=Decimal("0"),
            timeout_s=10.0,
            description=(
                "Verify PPTX slide count, text overflow limits, and color contrast."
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
        """Inspect PPTX archive or structured slide specs for layout violations."""
        raw_path = criterion.params.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            for ev in evidence:
                if ev.path.strip().lower().endswith(".pptx"):
                    raw_path = ev.path.strip()
                    break

        if not isinstance(raw_path, str) or not raw_path.strip():
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.uncertain,
                reason="No PPTX file path provided in criterion params or evidence.",
                confidence=0.0,
            )

        resolved = _resolve_path(raw_path.strip(), workspace_root)
        if not resolved.is_file():
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"PPTX file not found: {raw_path}",
                location=raw_path.strip(),
                confidence=1.0,
            )

        try:
            slides = _extract_slides_from_pptx(resolved)
        except Exception as exc:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Failed to parse PPTX '{raw_path}': {exc}",
                location=raw_path.strip(),
                confidence=1.0,
            )

        exact_slides = _as_int(criterion.params.get("exact_slides"))
        min_slides = _as_int(criterion.params.get("min_slides"))
        max_slides = _as_int(criterion.params.get("max_slides"))
        max_chars = _as_int(criterion.params.get("max_chars_per_slide"), 1200) or 1200
        raw_contrast = criterion.params.get("min_contrast", 3.0)
        min_contrast = (
            float(raw_contrast) if isinstance(raw_contrast, int | float) else 3.0
        )

        count = len(slides)
        if exact_slides is not None and count != exact_slides:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Expected exactly {exact_slides} slide(s), found {count}.",
                location=f"{raw_path}:slides",
                confidence=1.0,
            )
        if min_slides is not None and count < min_slides:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Expected >= {min_slides} slide(s), found {count}.",
                location=f"{raw_path}:slides",
                confidence=1.0,
            )
        if max_slides is not None and count > max_slides:
            return CheckResult(
                criterion_id=criterion.id,
                checker=self._meta.id,
                outcome=CheckOutcome.fail,
                reason=f"Expected <= {max_slides} slide(s), found {count}.",
                location=f"{raw_path}:slides",
                confidence=1.0,
            )

        for slide_idx, text, bg, fg in slides:
            if len(text) > max_chars:
                return CheckResult(
                    criterion_id=criterion.id,
                    checker=self._meta.id,
                    outcome=CheckOutcome.fail,
                    reason=(
                        f"Slide {slide_idx} text overflow: {len(text)} chars "
                        f"exceeds limit {max_chars}."
                    ),
                    location=f"{raw_path}:slide:{slide_idx}",
                    confidence=1.0,
                )
            if bg is not None and fg is not None:
                ratio = _contrast_ratio(bg, fg)
                if ratio < min_contrast:
                    return CheckResult(
                        criterion_id=criterion.id,
                        checker=self._meta.id,
                        outcome=CheckOutcome.fail,
                        reason=(
                            f"Slide {slide_idx} low color contrast ({ratio:.2f} < "
                            f"{min_contrast:.2f}) "
                            f"between #{fg} and #{bg}."
                        ),
                        location=f"{raw_path}:slide:{slide_idx}",
                        confidence=1.0,
                    )

        return CheckResult(
            criterion_id=criterion.id,
            checker=self._meta.id,
            outcome=CheckOutcome.pass_,
            reason=f"PPTX layout valid across {count} slide(s).",
            evidence_refs=[EvidenceRef(kind="pptx", path=raw_path.strip())],
            confidence=1.0,
        )


__all__ = ["PptxLayoutChecker"]
