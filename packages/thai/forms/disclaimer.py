"""Mandatory legal and tax disclaimer helpers for Thai formal documents.

Callers: packages/thai/forms/engine.py, templates/*/render.py, templates/__init__.py.
Constraints: Every generated Thai legal/tax draft must include DISCLAIMER_TH.
"""

from __future__ import annotations

from typing import Final

DISCLAIMER_TH: Final[str] = (
    "เอกสารนี้จัดทำขึ้นเพื่อช่วยร่างเบื้องต้นเท่านั้น "
    "ไม่ใช่คำปรึกษาทางกฎหมายหรือภาษีจากผู้ประกอบวิชาชีพ "
    "โปรดตรวจสอบความถูกต้องกับผู้เชี่ยวชาญหรือหน่วยงานที่เกี่ยวข้องก่อนใช้งานจริง"
)

_DISCLAIMER_CORE_SNIPPET: Final[str] = "ไม่ใช่คำปรึกษาทางกฎหมายหรือภาษี"


def has_disclaimer(text: str) -> bool:
    """Return True if the required Thai disclaimer is present in text."""
    return _DISCLAIMER_CORE_SNIPPET in text


def ensure_disclaimer(text: str) -> str:
    """Append DISCLAIMER_TH to text if it is not already present."""
    stripped = text.rstrip()
    if has_disclaimer(stripped):
        return text
    if not stripped:
        return DISCLAIMER_TH
    return f"{stripped}\n\n{DISCLAIMER_TH}"


__all__ = ["DISCLAIMER_TH", "ensure_disclaimer", "has_disclaimer"]
