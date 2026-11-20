"""User language detection and response language policy (Thai default 'th').

Callers: prompt_builder, planner, reflector, finish_report, and agent runtime.
Constraints: Defaults to 'th'; switches to 'en' when user writes or asks in English.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from pydantic import BaseModel, ConfigDict

from packages.agent_core.state import AgentRuntimeState
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock

DEFAULT_LANGUAGE: Final[str] = "th"
SUPPORTED_LANGUAGES: Final[frozenset[str]] = frozenset({"th", "en"})

_THAI_CHAR_RE: Final[re.Pattern[str]] = re.compile(r"[\u0E00-\u0E7F]")
_LATIN_CHAR_RE: Final[re.Pattern[str]] = re.compile(r"[A-Za-z]")
_LATIN_WORD_RE: Final[re.Pattern[str]] = re.compile(r"\b[A-Za-z]{2,}\b")
_CODE_FENCE_RE: Final[re.Pattern[str]] = re.compile(r"```[\s\S]*?```|`[^`\n]+`")
_URL_PATH_RE: Final[re.Pattern[str]] = re.compile(
    r"https?://\S+|(?:/[\w.\-]+)+|\b[\w\-]+\.(?:py|ts|tsx|js|json|md|yaml|yml|sh|sql|pdf|csv|html)\b"
)
_EN_DIRECTIVE_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:respond|reply|answer|write|explain)\s+in\s+english|ภาษาอังกฤษ|ตอบเป็นภาษาอังกฤษ|ตอบภาษาอังกฤษ",
    re.IGNORECASE,
)
_TH_DIRECTIVE_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:respond|reply|answer|write|explain)\s+in\s+thai|ตอบเป็นภาษาไทย|ตอบภาษาไทย|สรุปเป็นภาษาไทย",
    re.IGNORECASE,
)


class LanguageDetectionResult(BaseModel):
    """Structured language classification result with character statistics."""

    model_config = ConfigDict(frozen=True)

    language: str
    thai_chars: int
    latin_chars: int
    confidence: float
    reason: str


def _strip_technical_noise(text: str) -> str:
    without_code = _CODE_FENCE_RE.sub(" ", text)
    return _URL_PATH_RE.sub(" ", without_code)


def normalize_language_code(
    code: str | None, *, default: str = DEFAULT_LANGUAGE
) -> str:
    """Normalize a language tag (e.g., 'th-TH', 'en_US') to 'th' or 'en'."""
    if not code or not code.strip():
        return default
    primary = code.strip().lower().replace("_", "-").split("-", 1)[0]
    if primary in SUPPORTED_LANGUAGES:
        return primary
    if primary in {"thai", "ไทย"}:
        return "th"
    if primary in {"eng", "english"}:
        return "en"
    return default


def analyze_language(
    text: str | None, *, default: str = DEFAULT_LANGUAGE
) -> LanguageDetectionResult:
    """Analyze user text and classify target response language ('th' or 'en')."""
    fallback = normalize_language_code(default, default=DEFAULT_LANGUAGE)
    if not text or not text.strip():
        return LanguageDetectionResult(
            language=fallback,
            thai_chars=0,
            latin_chars=0,
            confidence=1.0,
            reason="empty_input_default",
        )
    if _TH_DIRECTIVE_RE.search(text):
        th_n = len(_THAI_CHAR_RE.findall(text))
        en_n = len(_LATIN_CHAR_RE.findall(text))
        return LanguageDetectionResult(
            language="th",
            thai_chars=th_n,
            latin_chars=en_n,
            confidence=1.0,
            reason="explicit_thai_directive",
        )
    if _EN_DIRECTIVE_RE.search(text):
        th_n = len(_THAI_CHAR_RE.findall(text))
        en_n = len(_LATIN_CHAR_RE.findall(text))
        return LanguageDetectionResult(
            language="en",
            thai_chars=th_n,
            latin_chars=en_n,
            confidence=1.0,
            reason="explicit_english_directive",
        )

    cleaned = _strip_technical_noise(text)
    thai_chars = len(_THAI_CHAR_RE.findall(cleaned))
    latin_chars = len(_LATIN_CHAR_RE.findall(cleaned))
    latin_words = len(_LATIN_WORD_RE.findall(cleaned))
    total = thai_chars + latin_chars

    if total == 0:
        raw_th = len(_THAI_CHAR_RE.findall(text))
        raw_en = len(_LATIN_CHAR_RE.findall(text))
        lang = "en" if (raw_en > 0 and raw_th == 0) else fallback
        return LanguageDetectionResult(
            language=lang,
            thai_chars=raw_th,
            latin_chars=raw_en,
            confidence=0.6,
            reason="no_prose_tokens",
        )

    thai_ratio = thai_chars / total
    if thai_chars > 0 and (thai_ratio >= 0.10 or latin_words < 6):
        conf = round(max(0.65, min(1.0, 0.5 + thai_ratio)), 2)
        reason = "thai_script" if latin_chars == 0 else "mixed_thai_dominant"
        return LanguageDetectionResult(
            language="th",
            thai_chars=thai_chars,
            latin_chars=latin_chars,
            confidence=conf,
            reason=reason,
        )

    conf = round(max(0.7, min(1.0, 1.0 - thai_ratio)), 2)
    reason = "english_script" if thai_chars == 0 else "mixed_english_dominant"
    return LanguageDetectionResult(
        language="en",
        thai_chars=thai_chars,
        latin_chars=latin_chars,
        confidence=conf,
        reason=reason,
    )


def detect_language(text: str | None, *, default: str = DEFAULT_LANGUAGE) -> str:
    """Detect user language from text ('th' or 'en'), defaulting to 'th'."""
    return analyze_language(text, default=default).language


def _extract_message_text(msg: LLMMessage | str) -> str:
    if isinstance(msg, str):
        return msg
    parts = [b.text for b in msg.content if isinstance(b, TextBlock) and b.text.strip()]
    return "\n".join(parts)


def detect_conversation_language(
    messages: Sequence[LLMMessage | str], *, default: str = DEFAULT_LANGUAGE
) -> str:
    """Detect response language from the most recent user message in history."""
    for item in reversed(messages):
        if isinstance(item, LLMMessage) and item.role != LLMRole.user:
            continue
        text = _extract_message_text(item).strip()
        if text:
            return detect_language(text, default=default)
    return normalize_language_code(default, default=DEFAULT_LANGUAGE)


def resolve_response_language(
    source: AgentRuntimeState | Sequence[LLMMessage | str] | str | None = None,
    *,
    explicit_language: str | None = None,
    default: str = DEFAULT_LANGUAGE,
) -> str:
    """Resolve response language from explicit override, runtime state, or text."""
    if explicit_language and explicit_language.strip():
        return normalize_language_code(explicit_language, default=default)
    if isinstance(source, str):
        return detect_language(source, default=default)
    if isinstance(source, AgentRuntimeState):
        if source.messages:
            return detect_conversation_language(source.messages, default=default)
        if source.task is not None and source.task.prompt:
            return detect_language(source.task.prompt, default=default)
        return normalize_language_code(default, default=DEFAULT_LANGUAGE)
    if isinstance(source, Sequence):
        return detect_conversation_language(source, default=default)
    return normalize_language_code(default, default=DEFAULT_LANGUAGE)


__all__ = [
    "DEFAULT_LANGUAGE",
    "SUPPORTED_LANGUAGES",
    "LanguageDetectionResult",
    "analyze_language",
    "detect_conversation_language",
    "detect_language",
    "normalize_language_code",
    "resolve_response_language",
]
