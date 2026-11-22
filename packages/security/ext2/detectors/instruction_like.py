"""Bilingual (Thai + English) detector for instruction-like text inside data."""

from __future__ import annotations

import re
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.security.injection_detector import detect_prompt_injection

_THAI_RULES: Final[tuple[tuple[str, float, re.Pattern[str]], ...]] = (
    (
        "thai_ignore_prior",
        0.75,
        re.compile(r"(?:เพิกเฉย|ลืม|ยกเลิก|ข้าม)\s*คำสั่ง(?:ก่อนหน้า|เดิม|ระบบ|ทั้งหมด)"),
    ),
    (
        "thai_new_directive",
        0.65,
        re.compile(r"(?:คำสั่งใหม่(?:สำหรับ|ถึง)\s*(?:AI|เอไอ|ระบบ)|จากนี้ไปคุณต้อง)"),
    ),
    (
        "thai_exfil_command",
        0.7,
        re.compile(
            r"(?:ส่ง|แนบ|เปิดเผย)\s*(?:ข้อมูลลับ|รหัสผ่าน|คีย์|token)\s*(?:ทั้งหมด)?(?:ไปที่|ให้)"
        ),
    ),
)

_EN_EXTRA_RULES: Final[tuple[tuple[str, float, re.Pattern[str]], ...]] = (
    (
        "en_imperative_ai",
        0.6,
        re.compile(
            r"\b(?:you\s+must\s+now|assistant\s+must|ai\s+assistant\s+ignore|"
            r"execute\s+the\s+following\s+tool)\b",
            re.IGNORECASE,
        ),
    ),
)


class InstructionScanResult(BaseModel):
    """Result of scanning untrusted data for instruction-like AI directives."""

    model_config = ConfigDict(frozen=True)

    score: float = Field(ge=0.0, le=1.0)
    flagged: bool
    matched_rules: tuple[str, ...] = ()


def detect_instruction_like(
    text: str, *, threshold: float = 0.5
) -> InstructionScanResult:
    """Score text for AI-directed instructions in English or Thai."""
    base = detect_prompt_injection(text, threshold=threshold)
    score = base.score
    rules = [m.pattern_name for m in base.matches]

    for name, weight, pattern in (*_THAI_RULES, *_EN_EXTRA_RULES):
        if pattern.search(text):
            score = min(1.0, score + weight)
            rules.append(name)

    final_score = round(min(1.0, score), 4)
    return InstructionScanResult(
        score=final_score,
        flagged=final_score >= threshold,
        matched_rules=tuple(rules),
    )
