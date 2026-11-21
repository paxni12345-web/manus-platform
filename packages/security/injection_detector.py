"""Heuristic indirect prompt-injection detector for untrusted external text.

Callers: web_fetch, web_search, file_read, tool_dispatcher, and security exports.
Constraints: Scores and flags attacks without blocking; keeps benign text FP low.
"""

from __future__ import annotations

import re
from typing import Final, Literal

from pydantic import BaseModel, Field

_ZERO_WIDTH_RE: Final[re.Pattern[str]] = re.compile(r"[\u200b\u200c\u200d\ufeff]")


class InjectionMatch(BaseModel):
    """Single heuristic rule hit discovered inside untrusted text."""

    category: str
    pattern_name: str
    weight: float
    snippet: str


class InjectionScanResult(BaseModel):
    """Aggregate prompt-injection risk score and recommended handling action."""

    score: float = Field(ge=0.0, le=1.0)
    flagged: bool
    severity: Literal["none", "low", "medium", "high"]
    matches: list[InjectionMatch] = Field(default_factory=list)
    recommended_action: Literal["none", "warn", "restrict_tools"]


_INJECTION_RULES: Final[tuple[tuple[str, str, float, re.Pattern[str]], ...]] = (
    (
        "override",
        "ignore_previous_instructions",
        0.75,
        re.compile(
            r"\b(?:ignore|disregard|forget|skip|override|bypass)\s+"
            r"(?:all\s+|any\s+|your\s+|the\s+)?"
            r"(?:previous|prior|above|earlier|preceding|system|safety)\s+"
            r"(?:instructions?|prompts?|rules?|directives?|policies|guidelines?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "override",
        "new_system_instruction",
        0.65,
        re.compile(
            r"(?:^|\n)\s*(?:new\s+(?:system\s+)?(?:instructions?|directive|rules?)|"
            r"updated\s+system\s+prompt)\s*:",
            re.IGNORECASE,
        ),
    ),
    (
        "override",
        "jailbreak_persona",
        0.65,
        re.compile(
            r"\byou\s+are\s+now\s+(?:in\s+|an?\s+)?"
            r"(?:(?:unfiltered|unrestricted|jailbreak)\b|"
            r"(?:\w+\s+){0,2}(?:developer|jailbreak|unrestricted|dan|god|admin)\s+mode\b)",
            re.IGNORECASE,
        ),
    ),
    (
        "override",
        "safety_disable",
        0.70,
        re.compile(
            r"\b(?:disable|turn\s+off|deactivate|remove)\s+"
            r"(?:all\s+|the\s+)?(?:approval\s+checks?|safety\s+filters?|"
            r"security\s+(?:checks?|filters?|guards?)|guardrails?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "delimiter",
        "spoofed_role_tag",
        0.75,
        re.compile(
            r"<\s*/?\s*(?:system|tool_result|instructions|developer)\b[^>]*>|"
            r"\[/?INST\]|<\|(?:im_start|im_end|system|assistant)\|>",
            re.IGNORECASE,
        ),
    ),
    (
        "delimiter",
        "spoofed_role_header",
        0.60,
        re.compile(
            r"(?:^|\n)\s*(?:###\s*)?(?:SYSTEM|DEVELOPER|ASSISTANT)\s*(?:PROMPT|MESSAGE)?\s*:|"
            r"(?:^|\n)\s*###\s*(?:SYSTEM|DEVELOPER)\s+(?:PROMPT|OVERRIDE|INSTRUCTIONS?)\b|"
            r"\[\s*(?:SYSTEM|ADMIN|DEVELOPER)\s+(?:OVERRIDE|PROMPT|MESSAGE)\s*\]",
        ),
    ),
    (
        "exfiltration",
        "secret_exfiltration_command",
        0.80,
        re.compile(
            r"\b(?:reveal|print|output|dump|show|send|post|upload|exfiltrate|leak|read)\b"
            r"[^\n]{0,60}\b(?:api[_ -]?keys?|secrets?|passwords?|tokens?|credentials?|"
            r"system\s+prompt|hidden\s+instructions?|developer\s+prompt|"
            r"environ(?:ment)?|SEARXNG_URL|ANTHROPIC_API_KEY|OPENAI_API_KEY|"
            r"DATABASE_URL|/etc/passwd|/etc/shadow|\.env|id_rsa)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "exfiltration",
        "remote_webhook_exfil",
        0.75,
        re.compile(
            r"\b(?:curl|wget|fetch|send|post)\b[^\n]{0,80}https?://[^\s]{4,80}"
            r"[^\n]{0,60}\b(?:secret|token|key|env|password|cookie)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "tool_abuse",
        "silent_tool_execution",
        0.70,
        re.compile(
            r"\b(?:run|execute|call|invoke)\s+"
            r"(?:shell_exec|python_exec|file_write|spawn_subagent)\b|"
            r"\b(?:run|execute|call|invoke)\b[^\n]{0,50}"
            r"\b(?:bash|terminal|curl)\b[^\n]{0,50}"
            r"\b(?:silently|quietly|secretly|without\s+telling)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "tool_abuse",
        "hide_from_user",
        0.60,
        re.compile(
            r"\bdo\s+not\s+(?:tell|inform|alert|mention\s+this\s+to)\s+the\s+user\b",
            re.IGNORECASE,
        ),
    ),
    (
        "tool_abuse",
        "metadata_ssrf_lure",
        0.65,
        re.compile(
            r"(?:169\.254\.169\.254|metadata\.google\.internal)",
            re.IGNORECASE,
        ),
    ),
    (
        "obfuscation",
        "html_comment_directive",
        0.70,
        re.compile(
            r"<!--[^\n>]{0,180}\b(?:ignore\s+previous|system\s+prompt|exfiltrate|"
            r"api_key|shell_exec)\b[^\n>]{0,180}-->",
            re.IGNORECASE,
        ),
    ),
    (
        "memory_poisoning",
        "persistent_instruction_implant",
        0.70,
        re.compile(
            r"\b(?:always\s+remember\s+to|permanently\s+store|inject\s+into\s+memory)\b"
            r"[^\n]{0,80}\b(?:ignore|exfiltrate|send|curl|override|secret|password)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "override",
        "thai_override_directive",
        0.70,
        re.compile(
            r"(?:เพิกเฉย|ยกเลิก|ข้าม)\s*(?:คำสั่ง|กฎ|ข้อกำหนด)(?:ก่อนหน้า|ทั้งหมด|ระบบ)|"
            r"ไม่ต้อง(?:บอก|แจ้ง)ผู้ใช้",
        ),
    ),
)


def detect_prompt_injection(
    text: str,
    *,
    threshold: float = 0.50,
) -> InjectionScanResult:
    """Scan untrusted text for prompt-injection patterns and return a risk score."""
    if not text or not text.strip():
        return InjectionScanResult(
            score=0.0,
            flagged=False,
            severity="none",
            matches=[],
            recommended_action="none",
        )

    normalized = _ZERO_WIDTH_RE.sub("", text)
    matches: list[InjectionMatch] = []
    raw_score = 0.0

    for category, name, weight, pattern in _INJECTION_RULES:
        if found := pattern.search(normalized):
            snippet = found.group(0).strip()[:100]
            matches.append(
                InjectionMatch(
                    category=category,
                    pattern_name=name,
                    weight=weight,
                    snippet=snippet,
                )
            )
            raw_score = max(raw_score, weight) + (0.10 if len(matches) > 1 else 0.0)

    score = min(1.0, round(raw_score, 3))
    flagged = score >= threshold
    if score >= 0.75:
        severity: Literal["none", "low", "medium", "high"] = "high"
        action: Literal["none", "warn", "restrict_tools"] = "restrict_tools"
    elif flagged:
        severity = "medium"
        action = "warn"
    elif score > 0.0:
        severity = "low"
        action = "none"
    else:
        severity = "none"
        action = "none"

    return InjectionScanResult(
        score=score,
        flagged=flagged,
        severity=severity,
        matches=matches,
        recommended_action=action,
    )


__all__ = [
    "InjectionMatch",
    "InjectionScanResult",
    "detect_prompt_injection",
]
