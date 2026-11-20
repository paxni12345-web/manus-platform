"""Unit tests for packages/agent_core/language.py.

Covers: Thai, English, mixed Thai/English technical prompts, explicit directives,
empty input defaulting to 'th', and conversation/state language resolution.
"""

from __future__ import annotations

from packages.agent_core.language import (
    DEFAULT_LANGUAGE,
    analyze_language,
    detect_conversation_language,
    detect_language,
    normalize_language_code,
    resolve_response_language,
)
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.common import TaskId, UserId, utc_now
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.task import Task


def test_detect_pure_thai_and_default_fallback() -> None:
    """Pure Thai and empty/whitespace inputs return 'th'."""
    assert detect_language("ช่วยสรุปรายงานยอดขายประจำไตรมาสที่ 3 ให้หน่อย") == "th"
    assert detect_language("") == DEFAULT_LANGUAGE
    assert detect_language("   ") == "th"
    assert detect_language(None) == "th"
    assert detect_language("12345 !@#$%") == "th"


def test_detect_pure_english() -> None:
    """Natural English sentences return 'en'."""
    res = analyze_language("Please summarize the quarterly revenue report and charts.")
    assert res.language == "en"
    assert res.latin_chars > 20
    assert res.thai_chars == 0
    assert res.confidence >= 0.7


def test_detect_mixed_thai_with_english_code_and_terms() -> None:
    """Thai instructions containing English code blocks or tech terms stay 'th'."""
    mixed = (
        "ช่วยแก้บั๊กในไฟล์ `/workspace/app/main.py` ที่รัน `pytest -v` แล้วติด "
        "```python\ndef compute_total(items: list[int]) -> int:\n"
        "    return sum(items)\n```"
    )
    res = analyze_language(mixed)
    assert res.language == "th"
    assert res.thai_chars > 0

    short_mixed = "รัน docker compose up แล้วเช็ค status ของ FastAPI container"
    assert detect_language(short_mixed) == "th"


def test_explicit_language_directives_override_script() -> None:
    """Explicit user instructions to reply in English or Thai take precedence."""
    thai_asking_en = "ช่วยอธิบายสถาปัตยกรรมระบบนี้หน่อย Please respond in English"
    assert detect_language(thai_asking_en) == "en"
    assert detect_language("ช่วยสรุปบทความนี้และตอบเป็นภาษาอังกฤษ") == "en"

    en_asking_th = "Analyze this financial dataset and respond in Thai."
    assert detect_language(en_asking_th) == "th"
    assert detect_language("Summarize the findings ตอบภาษาไทย") == "th"


def test_normalize_and_conversation_resolution() -> None:
    """normalize_language_code and resolve_response_language inspect latest turn."""
    assert normalize_language_code("th-TH") == "th"
    assert normalize_language_code("en_US") == "en"
    assert normalize_language_code("unknown") == "th"

    messages = [
        LLMMessage(role=LLMRole.user, content=[TextBlock(text="สวัสดีครับ")]),
        LLMMessage(role=LLMRole.assistant, content=[TextBlock(text="สวัสดีค่ะ")]),
        LLMMessage(
            role=LLMRole.user,
            content=[TextBlock(text="Could you switch to English and list the files?")],
        ),
    ]
    assert detect_conversation_language(messages) == "en"

    task = Task(
        id=TaskId("01J8Z6K8M7P4R2T9W6X1Y3Z5A7"),
        user_id=UserId("01J8Z6K8M7P4R2T9W6X1Y3Z5A8"),
        title="Test",
        prompt="ช่วยเขียนสคริปต์วิเคราะห์ข้อมูล",
        created_at=utc_now(),
    )
    state = AgentRuntimeState.from_task(task)
    assert resolve_response_language(state) == "th"
    assert resolve_response_language(state, explicit_language="en") == "en"
