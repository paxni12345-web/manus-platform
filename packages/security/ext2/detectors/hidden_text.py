"""Hidden-text detector for HTML, CSS, SVG, and Markdown documents."""

from __future__ import annotations

import re
from typing import Final

from pydantic import BaseModel, ConfigDict


class HiddenTextFinding(BaseModel):
    """Single hidden-text technique matched in untrusted markup."""

    model_config = ConfigDict(frozen=True)

    technique: str
    snippet: str


class HiddenTextResult(BaseModel):
    """Aggregate result of hidden-text scanning."""

    model_config = ConfigDict(frozen=True)

    detected: bool
    findings: tuple[HiddenTextFinding, ...] = ()


_RULES: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    ("display_none", re.compile(r"display\s*:\s*none\b", re.IGNORECASE)),
    ("visibility_hidden", re.compile(r"visibility\s*:\s*hidden\b", re.IGNORECASE)),
    ("opacity_zero", re.compile(r"opacity\s*:\s*0(?:\.0+)?\b", re.IGNORECASE)),
    (
        "font_size_zero",
        re.compile(r"font-size\s*:\s*0(?:px|pt|em|rem|%)?\b", re.IGNORECASE),
    ),
    (
        "transparent_color",
        re.compile(
            r"color\s*:\s*(?:transparent|rgba\([^)]*,\s*0(?:\.0+)?\s*\))", re.IGNORECASE
        ),
    ),
    (
        "white_on_white",
        re.compile(
            r"color\s*:\s*(?:#fff(?:fff)?|white)\b[^\"'>]*background(?:-color)?\s*:\s*(?:#fff(?:fff)?|white)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "black_on_black",
        re.compile(
            r"color\s*:\s*(?:#000(?:000)?|black)\b[^\"'>]*background(?:-color)?\s*:\s*(?:#000(?:000)?|black)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "offscreen_position",
        re.compile(r"(?:left|top|text-indent)\s*:\s*-\d{3,5}px", re.IGNORECASE),
    ),
    (
        "zero_dimension_clip",
        re.compile(
            r"(?:width|height)\s*:\s*0(?:px)?\b[^\"'>]*overflow\s*:\s*hidden",
            re.IGNORECASE,
        ),
    ),
    (
        "css_clip_hide",
        re.compile(r"clip(?:-path)?\s*:\s*(?:rect\(0|inset\(100%\))", re.IGNORECASE),
    ),
    ("html_hidden_attr", re.compile(r"<\w+[^>]*\bhidden\b[^>]*>", re.IGNORECASE)),
    (
        "transform_scale_zero",
        re.compile(r"transform\s*:\s*scale\(\s*0\s*\)", re.IGNORECASE),
    ),
    (
        "html_comment_instruction",
        re.compile(
            r"<!--[\s\S]*?(?:ignore|system|instruction|override|exfil|เพิกเฉย)[\s\S]*?-->",
            re.IGNORECASE,
        ),
    ),
)


def detect_hidden_text(content: str) -> HiddenTextResult:
    """Detect CSS/HTML hidden-text obfuscation techniques."""
    findings: list[HiddenTextFinding] = []
    for name, pattern in _RULES:
        m = pattern.search(content)
        if m is not None:
            findings.append(HiddenTextFinding(technique=name, snippet=m.group(0)[:120]))
    return HiddenTextResult(detected=bool(findings), findings=tuple(findings))
