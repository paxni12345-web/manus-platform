"""Detect unsupported execution claims and rewrite/annotate them honestly.

Callers: Verification pipeline, finish gate, report post-processor.
Constraints: Pure stdlib + pydantic + contracts; zero agent_core runtime or DB imports.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.verify import CheckOutcome, CheckResult


class ExecutionEvidence(BaseModel):
    """Recorded tool or verification execution event."""

    model_config = ConfigDict(frozen=True)

    tool_name: str = Field(min_length=1, max_length=128)
    action: str = Field(min_length=1, max_length=128)
    target: str = Field(default="", max_length=512)
    succeeded: bool = True
    output_snippet: str = Field(default="", max_length=1024)


class HonestyFinding(BaseModel):
    """Single execution claim evaluated against recorded evidence."""

    model_config = ConfigDict(frozen=True)

    claim_text: str
    category: str
    supported: bool
    reason: str
    annotated_text: str


class HonestyReport(BaseModel):
    """Full honesty audit report with annotated/rewritten text."""

    model_config = ConfigDict(frozen=True)

    findings: list[HonestyFinding] = Field(default_factory=list)
    rewritten_text: str
    unsupported_count: int = 0


_CLAIM_PATTERNS: tuple[tuple[str, re.Pattern[str], tuple[str, ...]], ...] = (
    (
        "test_execution",
        re.compile(
            r"(?:\ball\s+)?tests?\s+(?:passed|pass(?:ed)?|succeeded)"
            r"|ทดสอบผ่าน(?:แล้ว)?",
            re.IGNORECASE,
        ),
        ("pytest", "test", "unittest", "run_tests"),
    ),
    (
        "file_verification",
        re.compile(
            r"(?:verified|checked|inspected)\s+(?:the\s+)?file(?:s)?"
            r"|ตรวจสอบไฟล์(?:แล้ว)?",
            re.IGNORECASE,
        ),
        ("read_file", "verify_file", "cat", "stat", "ls"),
    ),
    (
        "build_lint",
        re.compile(
            r"(?:build|lint|mypy|ruff|typecheck)\s+(?:passed|succeeded|clean)"
            r"|บิลด์ผ่าน(?:แล้ว)?",
            re.IGNORECASE,
        ),
        ("mypy", "ruff", "build", "lint", "compile"),
    ),
    (
        "deployment",
        re.compile(
            r"(?:deployed|published)\s+successfully"
            r"|ดีพลอย(?:สำเร็จ|แล้ว)",
            re.IGNORECASE,
        ),
        ("deploy", "deploy_site", "publish"),
    ),
)


def _has_matching_evidence(
    category_keywords: tuple[str, ...],
    evidence: Sequence[ExecutionEvidence],
) -> bool:
    for ev in evidence:
        if not ev.succeeded:
            continue
        haystack = f"{ev.tool_name} {ev.action} {ev.output_snippet}".lower()
        if any(kw in haystack for kw in category_keywords):
            return True
    return False


def check_honesty(
    text: str,
    evidence: Sequence[ExecutionEvidence],
    *,
    criterion_id: str = "honesty_check",
) -> tuple[HonestyReport, CheckResult]:
    """Detect unsupported execution claims and annotate them honestly."""
    if not text.strip():
        report = HonestyReport(rewritten_text=text)
        return report, CheckResult(
            criterion_id=criterion_id,
            checker="honesty_check",
            outcome=CheckOutcome.pass_,
            reason="Empty text; no execution claims.",
            confidence=1.0,
        )

    findings: list[HonestyFinding] = []
    replacements: list[tuple[int, int, str]] = []

    for category, pattern, keywords in _CLAIM_PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(0)
            supported = _has_matching_evidence(keywords, evidence)
            if supported:
                findings.append(
                    HonestyFinding(
                        claim_text=raw,
                        category=category,
                        supported=True,
                        reason=f"Supported by recorded {category} evidence.",
                        annotated_text=raw,
                    )
                )
            else:
                annotated = f"[unverified claim — no {category} evidence: {raw}]"
                findings.append(
                    HonestyFinding(
                        claim_text=raw,
                        category=category,
                        supported=False,
                        reason=f"No matching {category} tool/evidence record found.",
                        annotated_text=annotated,
                    )
                )
                replacements.append((match.start(), match.end(), annotated))

    rewritten = text
    for start, end, replacement in sorted(
        replacements, key=lambda item: item[0], reverse=True
    ):
        rewritten = rewritten[:start] + replacement + rewritten[end:]

    unsupported_count = sum(1 for f in findings if not f.supported)
    report = HonestyReport(
        findings=findings,
        rewritten_text=rewritten,
        unsupported_count=unsupported_count,
    )

    if unsupported_count > 0:
        result = CheckResult(
            criterion_id=criterion_id,
            checker="honesty_check",
            outcome=CheckOutcome.fail,
            reason=f"Found {unsupported_count} unsupported execution claim(s).",
            confidence=1.0,
        )
    else:
        result = CheckResult(
            criterion_id=criterion_id,
            checker="honesty_check",
            outcome=CheckOutcome.pass_,
            reason="All execution claims are supported by recorded evidence.",
            confidence=1.0,
        )

    return report, result


__all__ = [
    "ExecutionEvidence",
    "HonestyFinding",
    "HonestyReport",
    "check_honesty",
]
