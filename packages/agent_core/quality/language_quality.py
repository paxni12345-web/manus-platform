"""Language quality checker: ensures output language matches user target (th/en).

Callers: agent_core/quality/self_check.py.
Constraints: Flags English-only output for Thai users and vice versa.
"""

from __future__ import annotations

from dataclasses import dataclass, field


def _count_scripts(text: str) -> tuple[int, int]:
    thai = sum(1 for ch in text if 0x0E00 <= ord(ch) <= 0x0E7F)
    latin = sum(1 for ch in text if ("A" <= ch <= "Z") or ("a" <= ch <= "z"))
    return thai, latin


@dataclass(slots=True)
class LanguageQualityResult:
    """Result of checking output language alignment and script consistency."""

    ok: bool
    detected_lang: str
    issues: list[str] = field(default_factory=list)


def check_language_quality(
    text: str, *, target_lang: str = "en"
) -> LanguageQualityResult:
    """Check whether text matches target_lang ('th' or 'en') cleanly."""
    cleaned = text.strip()
    if not cleaned:
        return LanguageQualityResult(
            ok=False, detected_lang="unknown", issues=["Empty response text"]
        )

    thai_cnt, latin_cnt = _count_scripts(cleaned)
    total = thai_cnt + latin_cnt
    detected = "th" if thai_cnt > latin_cnt else "en"
    issues: list[str] = []
    norm_target = target_lang.strip().lower()[:2]

    if norm_target == "th" and total > 0:
        thai_ratio = thai_cnt / total
        if thai_ratio < 0.25:
            issues.append(
                f"Expected Thai response, but Thai script ratio is {thai_ratio:.0%}."
            )
    elif norm_target == "en" and total > 0:
        latin_ratio = latin_cnt / total
        if latin_ratio < 0.50:
            issues.append(
                f"Expected English response; Latin script ratio is {latin_ratio:.0%}."
            )

    return LanguageQualityResult(
        ok=len(issues) == 0,
        detected_lang=detected,
        issues=issues,
    )
